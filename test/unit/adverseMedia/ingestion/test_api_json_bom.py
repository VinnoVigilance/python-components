from unittest.mock import patch
import pytest
import requests
from ingestion.apiCollector.transport import RequestsTransport

@pytest.mark.unit
@pytest.mark.parametrize('bom', [b'', b'\xef\xbb\xbf'])
def test_json_accepts_utf8_with_or_without_bom(bom):
    response = requests.Response()
    response.status_code = 200
    response.encoding = 'utf-8'
    response._content = bom + b'[{"id": 1}]'
    with patch.object(RequestsTransport, '_get', return_value=response):
        assert RequestsTransport().get_json('https://example.test') == [{'id': 1}]
