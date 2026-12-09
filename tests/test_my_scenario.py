"""Ваши тесты (микродоработка QA).

Выберите из своей таблицы тестовых сценариев два: негативный и граничный — и запишите их
по образцу из test_base.py. Уберите строку @pytest.mark.skip, когда тест готов.

Полезное:
  store.ITEMS["..."]            — объект стенда, можно поменять поле перед действием
  store.shift_clock(31)         — перемотать серверное время на 31 минуту вперёд
  monkeypatch.setenv(имя, зн.)  — поменять флаг или режим внешней системы внутри теста"""
import pytest

from app import store  # noqa: F401
from tests.helpers import as_user  # noqa: F401

MY_ITEM = "FB-101"   # TODO(OM3-QA): идентификатор объекта вашего сценария из app/data/seed.json
MY_USER = "owner_a"        # TODO(OM3-QA): пользователь, от имени которого идёт действие


@pytest.mark.skip(reason="TODO(OM3-QA): негативный сценарий")
def test_negative(client):
    # Given: ...
    # When: ...
    # Then: ...
    assert False, "напишите тест"


@pytest.mark.skip(reason="TODO(OM3-QA): граничный сценарий")
def test_corner_case(client):
    # Given: ...
    # When: ...
    # Then: ...
    assert False, "напишите тест"
