"""Движок сценариев: читает scenarios/*.yaml и выполняет действия по описанным там правилам."""
from pathlib import Path

import yaml

from app import audit, config, partner, rules

SCENARIOS: dict = {}


class FeatureDisabled(Exception):
    pass


class ActionRejected(Exception):
    def __init__(self, code: str, text: str):
        super().__init__(text)
        self.code = code            # forbidden | conflict | rule | unknown | config


def load() -> None:
    """Прочитать и проверить все файлы сценариев. Ошибка в YAML видна сразу, при запуске."""
    SCENARIOS.clear()
    for path in sorted((Path(__file__).parent.parent / "scenarios").glob("*.yaml")):
        sc = yaml.safe_load(path.read_text(encoding="utf-8"))
        for name, action in (sc.get("actions") or {}).items():
            targets = action["from"] + [action["to"], action.get("on_fail"), action.get("on_bad_data")]
            unknown = [s for s in targets if s and s not in sc["states"]]
            if unknown:
                raise ValueError(f"{path.name}: в действии {name} есть состояния не из списка states: {unknown}")
        SCENARIOS[sc["scenario"]] = sc


def available(item: dict, user: dict) -> bool:
    """Доступен ли сценарий: off — никому, pilot — только пилоту, on — всем."""
    mode = config.flag(SCENARIOS[item["scenario"]]["feature_flag"])
    if mode == "pilot":
        return bool(item.get("pilot") or user.get("pilot"))
    return mode == "on"


def _has_role(user: dict, item: dict, roles) -> bool:
    if "owner" in roles and item["owner"] == user["login"]:
        return True
    return bool(set(user["roles"]) & set(roles))


def _audit(sc: dict, event: str, user: dict, item: dict, result: str, details: str = "") -> None:
    if event in (sc.get("audit") or []):          # в журнал попадает только то, что перечислено в сценарии
        audit.log(event, user["login"], item["id"], result, details)


def allowed_actions(item: dict, user: dict) -> list:
    sc = SCENARIOS[item["scenario"]]
    if not available(item, user):
        return []
    return [name for name, a in (sc.get("actions") or {}).items()
            if item["state"] in a["from"] and _has_role(user, item, a.get("roles", []))]


def perform(item: dict, name: str, user: dict) -> dict:
    sc = SCENARIOS[item["scenario"]]
    if not available(item, user):
        raise FeatureDisabled("функция выключена")
    action = (sc.get("actions") or {}).get(name)
    if action is None:
        raise ActionRejected("unknown", f"в сценарии нет действия {name}")
    if not _has_role(user, item, action.get("roles", [])):
        _audit(sc, "access_denied", user, item, "denied", name)
        raise ActionRejected("forbidden", "недостаточно прав для этого действия")
    if item["state"] not in action["from"]:
        text = "уже выполнено" if item["state"] == action["to"] else f"действие недоступно в состоянии {item['state']}"
        raise ActionRejected("conflict", text)
    if action.get("guard"):
        guard = getattr(rules, action["guard"], None)
        if guard is None:
            raise ActionRejected("config", f"в app/rules.py нет правила {action['guard']}")
        ok, reason = guard(item, user)
        if not ok:
            _audit(sc, name, user, item, "rejected", reason)
            raise ActionRejected("rule", reason)
    deliveries = 1
    if action.get("calls"):
        try:
            answer = partner.call(action["calls"], item)
        except partner.PartnerError as err:
            item["state"] = action.get("on_fail", item["state"])       # запасной путь
            _audit(sc, name, user, item, "fallback", str(err))
            return {"result": "fallback", "state": item["state"], "message": f"{err}. Попробуйте ещё раз позже"}
        if answer["suspicious"] and action.get("on_bad_data"):
            item["state"] = action["on_bad_data"]                      # сомнительные данные — на ручной разбор
            _audit(sc, name, user, item, "review", "данные внешней системы вызывают сомнение")
            return {"result": "review", "state": item["state"], "message": "нужна ручная проверка"}
        deliveries = answer["deliveries"]
    applied = 0
    for _ in range(deliveries):                                        # событие могло прийти дважды
        if item["state"] in action["from"]:
            for field, delta in (action.get("add") or {}).items():
                item[field] = item.get(field, 0) + delta
            item["state"] = action["to"]
            applied += 1
    _audit(sc, name, user, item, "done", f"применено раз: {applied}")
    return {"result": "done", "state": item["state"], "applied": applied}


load()
