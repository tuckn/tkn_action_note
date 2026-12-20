"""Read YAML nodes without converting dates, IDs or text into Python objects."""

import yaml

LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class InvalidYaml(ValueError):
    """Invalid YAML input or structure."""


def mapping(text: str) -> dict[str, tuple[yaml.ScalarNode, yaml.Node]]:
    try:
        root = yaml.compose(text, Loader=LOADER)
    except (yaml.YAMLError, RecursionError) as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" ({mark.line + 1}行目)" if mark else ""
        raise ValueError(f"YAMLを解析できません{where}") from exc
    if not isinstance(root, yaml.MappingNode):
        raise InvalidYaml("YAMLの最上位はマッピングにしてください")
    result = {}
    for key, node in root.value:
        if not isinstance(key, yaml.ScalarNode) or key.value in result:
            raise ValueError("項目名が不正または重複しています")
        result[key.value] = (key, node)
    return result
