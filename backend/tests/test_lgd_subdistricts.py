from unittest.mock import Mock

import pytest

from app.services.directory_service import (
    LocationDirectoryService,
    MaharashtraOfficialLgdProvider,
    OpenLgdDirectoryProvider,
)


class _Response:
    def __init__(self, body, ok=True):
        self.body = body
        self.ok = ok

    def json(self):
        return self.body


def test_open_lgd_subdistricts_keep_parent_and_upstream_provenance():
    provider = OpenLgdDirectoryProvider("https://lgd.test/v1", "missing.json")
    provider.session.get = Mock(return_value=_Response({
        "success": True,
        "data": [
            {"code": "4821", "name": "Haveli", "state_code": "27", "district_code": "490", "district_name": "Pune"},
            {"code": "4822", "name": "Invalid Parent", "district_code": "491"},
        ],
        "meta": {
            "source_date": "2026-09-23",
            "ingested_at": "2026-09-24T00:00:00Z",
            "attribution": {"source": "Ministry of Panchayati Raj — LGD", "license": "GODL-India"},
        },
    }))

    items, meta = provider.fetch_subdistricts(district_code="490", state_code="27")

    assert items == [{
        "code": "4821", "name": "Haveli", "district_code": "490", "district_name": "Pune", "state_code": "27"
    }]
    assert meta["source_date"] == "2026-09-23"
    assert provider.session.get.call_args.kwargs["params"] == {"district": "490", "state": "27"}


def test_maharashtra_taluka_adapter_uses_documented_post_fields_and_parent():
    provider = MaharashtraOfficialLgdProvider("http://maha.test/API")
    provider.direct_session.post = Mock(return_value=_Response([
        {"districtcode": "490", "talukacode": "4821", "talukanameenglish": "Haveli"},
        {"districtcode": "491", "talukacode": "4822", "talukanameenglish": "Wrong District"},
    ]))

    assert provider.fetch_subdistricts("490") == [
        {"code": "4821", "name": "Haveli", "district_code": "490"}
    ]
    call = provider.direct_session.post.call_args
    assert call.args[0] == "http://maha.test/API/GetTalukasOfDistrict"
    assert call.kwargs["data"] == {"distcode": "490"}


def test_directory_service_caches_metadata_and_requires_a_parent_filter(monkeypatch):
    monkeypatch.delenv("LGD_NAPIX_BASE_URL", raising=False)
    service = LocationDirectoryService()
    service.open_provider.fetch_subdistricts = Mock(return_value=(
        [{"code": "4821", "name": "Haveli", "district_code": "490"}],
        {"source_date": "2026-09-23", "ingested_at": "2026-09-24T00:00:00Z",
         "attribution": {"source": "LGD", "license": "GODL-India"}},
    ))

    first = service.get_subdistricts(district_id="490", state_id="24")
    second = service.get_subdistricts(district_id="490", state_id="24")

    assert first["items"][0]["district_code"] == "490"
    assert first["meta"]["source_date"] == "2026-09-23"
    assert second["meta"]["cached"] is True
    service.open_provider.fetch_subdistricts.assert_called_once()
    with pytest.raises(ValueError, match="Specify district_id"):
        service.get_subdistricts()


def test_directory_service_returns_expired_results_as_explicitly_stale(monkeypatch):
    service = LocationDirectoryService()
    old = ([{"code": "4821", "name": "Haveli", "district_code": "490"}], {
        "source": "india_lgd_index_mirror", "cached": False, "source_date": "2026-09-23"
    })
    service._subdistrict_stale["subdistricts:state:24:district:490"] = old
    service.open_provider.fetch_subdistricts = Mock(side_effect=RuntimeError("upstream offline"))

    result = service.get_subdistricts(district_id="490", state_id="24")

    assert result["items"] == old[0]
    assert result["meta"]["stale"] is True
    assert result["meta"]["source_date"] == "2026-09-23"


def test_subdistrict_route_validates_filter_and_preserves_meta(client):
    missing = client.get("/api/locations/subdistricts")
    assert missing.status_code == 400

    result = client.get("/api/locations/subdistricts?state_id=27&district_id=490")
    assert result.status_code == 200
    payload = result.get_json()
    assert payload["items"][0]["district_code"] == "490"
    assert payload["meta"]["source"] == "live"
