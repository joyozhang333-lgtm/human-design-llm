from fastapi.testclient import TestClient
import pytest

from human_design.web_api import HumanDesignWebStore, create_app


WINDOW = {
    "user_name": "虚构时段昵称", "birth_date": "2001-07-14", "start_time": "00:00",
    "end_time": "23:59", "timezone_name": "Asia/Shanghai",
}


def test_window_is_a_non_persistent_comparison_including_the_endpoints():
    store = HumanDesignWebStore()
    client = TestClient(create_app(store))
    response = client.post("/api/time-window", json=WINDOW)
    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]
    assert "noindex" in response.headers["x-robots-tag"]
    result = response.json()
    assert result["sample_count"] == 49
    assert result["end"].endswith("23:59:00+08:00")
    assert result["interval_minutes"] == 30
    assert not store.charts and "chart_id" not in result
    assert "user_name" not in result and WINDOW["user_name"] not in response.text
    assert len(result["facets"]) == 6
    assert not set(result["stable_channels"]) & set(result["variable_channels"])
    for facet in result["facets"]:
        assert facet["stable"] == (len(facet["changes"]) == 1)
        assert facet["changes"][0]["local"] == result["start"]
    for clock, index in [("00:00", 0), ("23:59", -1)]:
        chart = client.post("/api/charts", json={
            "user_name": WINDOW["user_name"],
            "birth_date": WINDOW["birth_date"], "birth_time": clock, "timezone_name": WINDOW["timezone_name"],
        }).json()
        for facet in result["facets"]:
            assert facet["changes"][index]["value"].startswith(chart["display_summary"][facet["key"]])


@pytest.mark.parametrize("patch", [
    {"start_time": "15:30", "end_time": "10:30"}, {"end_time": "00:00"},
    {"start_time": "08:30+02:00"}, {"end_time": "24:17"}, {"birth_date": "2001-02-29"},
    {"timezone_name": "Wrong/City"}, {"timezone_name": ""},
])
def test_bad_windows_cannot_create_charts(patch):
    response = TestClient(create_app()).post("/api/time-window", json=WINDOW | patch)
    assert response.status_code == 422


def test_short_windows_compare_each_minute():
    response = TestClient(create_app()).post("/api/time-window", json=WINDOW | {"end_time": "00:06"})
    assert response.json()["sample_count"] == 7


def test_missing_window_field_does_not_echo_nickname_or_birth_record():
    incomplete = {key: value for key, value in WINDOW.items() if key != "start_time"}
    response = TestClient(create_app()).post("/api/time-window", json=incomplete)
    assert response.status_code == 422
    assert WINDOW["user_name"] not in response.text and WINDOW["birth_date"] not in response.text


def test_private_reading_requires_no_model_even_when_keys_are_configured(monkeypatch):
    from human_design.generation import llm_engine

    def blocked():
        pytest.fail("A private reading should not resolve an external model")

    monkeypatch.setattr(llm_engine, "resolve_provider", blocked)
    client = TestClient(create_app(HumanDesignWebStore()))
    chart = client.post("/api/charts", json={
        "user_name": "小禾",
        "birth_date": "2024-11-03", "birth_time": "01:30-05:00", "timezone_name": "America/New_York"
    }).json()
    assert chart["chart"]["input"]["birth_datetime_local"].endswith("-05:00")
    assert chart["calculation_version"]
    body = {"chart_id": chart["chart_id"]}
    assert client.post("/api/readings/main", json=body).status_code == 200
    assert client.post("/api/readings/detail", json=body | {"key": "channels"}).status_code == 200
