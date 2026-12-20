"""Command line interface for Action notes."""

import argparse
import json
import sys
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from uuid import UUID

from . import config, console, create_note, editing, migration, search
from .markdown import Body
from .storage import diff

HELP = "結果は標準出力に一覧（--json で JSON）、ログは標準エラーに表示。成功は0、停止は2。"
PREVIEW = "ローカルの入力を読み差分だけ表示。通信・課金・レポートを含む書き込みなし"


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def parser():
    common = Parser(add_help=False, argument_default=argparse.SUPPRESS)
    common.add_argument("--json", action="store_true", help="結果をJSONで表示")
    common.add_argument("-q", "--quiet", action="store_true", help="エラーだけをログに表示")
    common.add_argument("-v", "--verbose", action="store_true", help="診断ログも表示")
    common.add_argument("--config", help="追加の設定ファイル")
    common.add_argument("--dir", help="Actionの置き場所。new ではこの直下に作成")
    common.add_argument("--place", help="設定の places にある置き場所の名前（default_place、または唯一の名前を使用）")
    root = Parser(
        prog="tkn-action-note",
        parents=[common],
        description="Actionノートを管理",
        epilog=HELP,
        allow_abbrev=False,
    )
    root.add_argument(
        "--version", action="version", version="%(prog)s " + version("tkn-action-note")
    )
    commands = root.add_subparsers(dest="command", required=True)

    def add(name, purpose, *, group=commands, write=False):
        sub = group.add_parser(
            name,
            parents=[common],
            help=purpose,
            description=purpose,
            epilog=HELP,
            allow_abbrev=False,
        )
        if write:
            sub.add_argument("--dry-run", action="store_true", help=PREVIEW)
        return sub

    settings = add("config", "設定を管理").add_subparsers(dest="operation", required=True)
    add("init", "ユーザーの設定を新規作成。既存の設定を保護", group=settings, write=True)
    add("list", "各設定と設定元を表示", group=settings)
    add("migrate", "旧設定の控えを取り、現在の形に移行。元のコメントは控えに残ります",
        group=settings, write=True)
    add("where", "置き場所とフォルダの設定を確認")
    create = add("new", "ノートを作成。--write なしは案のみ。--report は別途保存", write=True)
    create_note.add_arguments(create)
    create.add_argument("--standard-fields", action="store_true",
                        help="設定の frontmatter（足す・外す項目）を使わず、既定の項目で作る")
    find = add("find", "サブフォルダも含めて検索")
    find.add_argument("--repo", help="repositories への一致か title の部分一致")
    find.add_argument("--status", action="append", help="状態（複数可）")
    find.add_argument("--open", action="store_true", help="終了したActionを除く")
    find.add_argument("--next-by", choices=create_note.NEXT_BY)
    find.add_argument("--text", help="title または description の部分一致")
    find.add_argument("--all-places", action="store_true",
                      help="設定にあるすべての置き場所を検索（--dir・--place とは併用不可）")
    show = add("show", "1件の現在地を表示")
    show.add_argument("--log-lines", type=int, default=5, help="最新の記録の件数（既定5）")
    log = add("log", "Log に1行を追加し、確認状態と更新日時を更新", write=True)
    log.add_argument("--kind", required=True, choices=("DECIDED", "DONE", "CHECKED"))
    log.add_argument("--text", required=True, help="結論")
    log.add_argument("--date", help="YYYY-MM-DD（既定は今日）")
    change = add("set", "状態・次の作業を更新。状態の変更は同時に記録", write=True)
    change.add_argument("--status", choices=create_note.STATUSES)
    change.add_argument("--next-by", choices=(*create_note.NEXT_BY, ""), help="空なら解除")
    change.add_argument("--next-step", help="次の作業。空なら解除")
    change.add_argument("--completed", help="終了時の日付か日時（未設定なら既定は現在）")
    for sub in (find, show, log, change):
        sub.add_argument("--note-id", type=UUID, help="ノートのUUID")
        if sub != find:
            sub.add_argument("note", nargs="?", help="ノートのパス（--note-id で省略可）")
        if sub in (log, change):
            sub.add_argument("--actor", required=sub == log, help="記録の主体（状態変更時も必須）")
            sub.add_argument("--basis", required=sub == log, help="根拠（状態変更時も必須）")
    return root


def new(args, settings: config.Settings) -> dict:
    args.created = args.created or editing.timestamp()
    if hasattr(args, "dir"):
        args.dir = str(Path(args.dir).expanduser())
    else:
        folder = settings.directory()
        if create_note.TIME_PATTERN.fullmatch(args.created) and create_note.is_real_time(args.created):
            folder = settings.folder_for(datetime.fromisoformat(args.created))
        args.dir = str(folder)
    if args.file_name_prefix is None:
        args.file_name_prefix = settings.file_name_prefix
    if args.body_template is None and settings.body_template:
        args.body_template = str(settings.body_template)
    if not args.standard_fields:  # with it, only the fields named in this run change the usual ones
        if args.extra_field is None:
            args.extra_field = settings.extra_fields
        if args.omit_field is None:
            args.omit_field = settings.omit_fields
    result = create_note.create(args, dry_run=args.dry_run)
    if args.dry_run and "content" in result:
        if args.report:
            report = {k: v for k, v in result.items() if k != "content"}
            report["written"] = args.write
            result["reportDiff"] = diff(
                Path(args.report), "", json.dumps(report, ensure_ascii=False, indent=2) + "\n"
            )
        result["diff"] = diff(Path(result["path"]), "", result["content"])
    return result


def execute(args, log):
    command = args.command
    if command == "config" and args.operation == "init":
        if hasattr(args, "config") or hasattr(args, "dir") or hasattr(args, "place"):
            raise ValueError(
                "config init はユーザー設定専用です。--config・--dir・--place を外してください"
            )
        return config.initialize(args.dry_run)
    if command == "config" and args.operation == "migrate":
        if hasattr(args, "dir") or hasattr(args, "place"):
            raise ValueError("config migrate では --dir・--place を外してください")
        result = migration.migrate(getattr(args, "config", None), args.dry_run)
        if any(row["result"] in ("planned", "migrated") for row in result["files"]):
            log.info("移行後の設定から元のコメントは消えます。移行時に作る控えに残ります")
        return result
    everywhere = command == "find" and args.all_places
    if everywhere and (hasattr(args, "dir") or hasattr(args, "place")):
        raise ValueError("--all-places は、--dir・--place と一緒に指定できません")
    settings = config.resolve(
        getattr(args, "config", None), getattr(args, "dir", None), getattr(args, "place", None)
    )
    log.debug("設定ファイル %d 件", len(settings.loaded))
    if command in ("config", "where"):
        log.info("解決した設定を表示します")
        result = settings.describe()
        if command == "where" and settings.actions_dir is None:
            try:
                settings.directory()
            except ValueError as exc:
                result["errors"] = [str(exc)]
        return result
    if command == "new":
        return new(args, settings)
    if command == "find":
        return (search.find_everywhere if everywhere else search.find)(
            settings if everywhere else settings.directory(),
            repo=args.repo,
            statuses=args.status,
            open_only=args.open,
            next_by=args.next_by,
            text=args.text,
            note_id=args.note_id,
        )

    note = search.locate(settings, args.note, args.note_id)
    if command == "show":
        if args.log_lines < 0:
            raise ValueError("--log-lines は0以上にしてください")
        return {**note.summary(), **Body(note.body).show(args.log_lines)}
    options = {
        "now": editing.timestamp(),
        "dry_run": args.dry_run,
        "actor": args.actor,
        "basis": args.basis,
    }
    if command == "log":
        return editing.update(note, **options, kind=args.kind, text=args.text, date=args.date)
    return editing.update(
        note,
        **options,
        status=args.status,
        next_by=args.next_by,
        next_step=args.next_step,
        completed=args.completed,
    )


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace", newline="\n")
    argv = sys.argv[1:] if argv is None else argv
    log = console.logger()
    try:
        args = parser().parse_args(argv)
        quiet, verbose = hasattr(args, "quiet"), hasattr(args, "verbose")
        if quiet and verbose:
            raise ValueError("--quiet と --verbose は同時に指定できません")
        log = console.logger(quiet, verbose)
        result = execute(args, log)
    except config.SchemaError as exc:
        result = {"errors": [str(exc)], "config_errors": [exc.detail]}
    except (OSError, ValueError, RuntimeError) as exc:
        result = {"errors": [str(exc)]}
    return console.output(result, "--json" in argv, log)


if __name__ == "__main__":
    sys.exit(main())
