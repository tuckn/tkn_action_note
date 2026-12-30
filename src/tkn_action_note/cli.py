"""Command line interface for Action notes."""

import argparse
import json
import sys
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from uuid import UUID

from . import config, console, create_note, editing, migration, review, search, validation
from .markdown import Body
from .storage import diff
from .wording import WORDINGS, wording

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
    change.add_argument("--next-by", choices=(*create_note.NEXT_BY, ""), help="空なら解除")
    change.add_argument("--next-step", help="次の作業。空なら解除")
    change.add_argument("--text", help="状態の変更と一緒に記録する結論（既定は、変えた項目と値）")
    decision = add("decision", "判断待ちの項目を管理").add_subparsers(dest="operation", required=True)
    ask = add("add", "判断待ちに項目を足し、nextBy・nextStep を合わせる", group=decision, write=True)
    ask.add_argument("--question", required=True, help="問い")
    ask.add_argument("--recommend", required=True, help="推奨案")
    ask.add_argument("--reason", required=True, help="推奨する理由")
    ask.add_argument("--details", required=True, help="詳細へのリンク")
    resolve = add("resolve", "決まった項目を消し、同時に DECIDED の行を記録", group=decision, write=True)
    withdraw = add("withdraw", "取り下げる項目を消し、同時に DONE の行を記録", group=decision, write=True)
    for sub in (ask, resolve, withdraw):
        sub.add_argument("--next-step", help="次の作業（判断待ちが残るときの既定は、件数と1件目の問い）")
    for sub in (resolve, withdraw):
        sub.add_argument("--next-by", choices=(*create_note.NEXT_BY, ""),
                         help="判断待ちが残らないときは必須。待つものがなければ空")
        sub.add_argument("--text", required=True, help="結論")
    task = add("task", "作業の項目を管理").add_subparsers(dest="operation", required=True)
    tick = add("check", "作業（複数可）にチェックと終えた日を付け、同時に DONE の行を1つ記録",
               group=task, write=True)
    tick.add_argument("--done", help="終えた日 YYYY-MM-DD（既定は今日。不明なら空）")
    tick.add_argument("--text", help="結論（作業が1件だけのときの既定は、その作業の名前）")
    tick.add_argument("--item", required=True, action="append",
                      help="作業の文、または1件に決まるその一部（複数可）")
    for sub in (change, tick):
        sub.add_argument("--status", choices=create_note.STATUSES, help="状態")
        sub.add_argument("--completed", help="終了時の日付か日時（未設定なら既定は現在）")
    for sub in (resolve, withdraw):
        sub.add_argument("--item", required=True, help="項目の文、または1件に決まるその一部")
    validate = add("validate", "ノートの形を検査。書き込みなし。違いがあっても終了コードは0")
    since = add("review-diff", "最後に accepted だったcommitからの差分をGitの履歴から表示。書き込みなし")

    for sub in (find, show, log, change, ask, resolve, withdraw, tick, validate, since):
        sub.add_argument("--note-id", type=UUID, help="ノートのUUID")
        if sub != find:
            sub.add_argument("note", nargs="?", help="ノートのパス（--note-id で省略可）")
        if sub in (log, change, withdraw, tick):
            needed = sub != change
            sub.add_argument("--actor", required=needed, help="記録の主体（状態変更時も必須）")
            sub.add_argument("--basis", required=needed, help="根拠（状態変更時も必須）")
        if sub in (log, change, ask, resolve, withdraw, tick):
            sub.add_argument("--language", choices=tuple(WORDINGS),
                             help="書く行の言語（既定は、最新の記録の行、設定の language、ja の順）")
    resolve.add_argument("--actor", default="user", help="user（既定）か user, via <処理名>")
    resolve.add_argument("--basis", required=True, help="根拠")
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
    args.language = args.language or wording(settings.language).code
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
    if command == "validate":
        return validation.validate(note)
    if command == "review-diff":
        return review.since_accepted(note)
    chosen = wording(args.language) if args.language else Body(note.body).wording()
    options = {
        "now": editing.timestamp(),
        "dry_run": args.dry_run,
        "words": chosen or wording(settings.language),
    }
    if command == "decision" and args.operation == "add":
        return editing.add_decision(
            note, **options, question=args.question, recommend=args.recommend,
            reason=args.reason, details=args.details, next_step=args.next_step,
        )
    options.update(actor=args.actor, basis=args.basis)
    if command == "decision":
        return editing.close_decision(
            note, **options, item=args.item, text=args.text,
            kind="DECIDED" if args.operation == "resolve" else "DONE",
            next_by=args.next_by, next_step=args.next_step,
        )
    if command == "task":
        return editing.check_tasks(
            note, **options, items=args.item, done=args.done, text=args.text,
            status=args.status, completed=args.completed,
        )
    if command == "log":
        return editing.update(note, **options, kind=args.kind, text=args.text, date=args.date)
    return editing.update(
        note,
        **options,
        status=args.status,
        next_by=args.next_by,
        next_step=args.next_step,
        completed=args.completed,
        text=args.text,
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
