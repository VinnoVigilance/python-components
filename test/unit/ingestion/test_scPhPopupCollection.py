"""Exercise the configured Supreme Court popup limits without a live browser."""

from unittest.mock import MagicMock, patch

import pytest
from selenium.common.exceptions import TimeoutException

from ingestion.bypassCollector.actions.collectPopupProfilesAction import CollectPopupProfilesAction
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS


pytestmark = pytest.mark.unit


@pytest.mark.parametrize("count,expected", [(0, False), (1, True), (13, True)])
def test_configured_collection_collects_all_published_profiles(count, expected):
    config, = [a for a in WATCHLIST_CONFIGS["SC_PH_INCUMBENT_JUSTICES"]["bypass_config"]["actions"]
               if a["action"] == "collect_popup_profiles"]
    engine = MagicMock()
    driver = engine.sb.driver
    links = [MagicMock() for _ in range(count)]
    for index, link in enumerate(links):
        link.get_dom_attribute.return_value = f"popup-{index}"
    driver.find_elements.return_value = links
    profile = MagicMock()
    profile.get_attribute.return_value = "<article>Complete profile</article>"
    action = CollectPopupProfilesAction()
    context = {}

    class ImmediateWait:
        def __init__(self, current_driver, timeout):
            assert current_driver is driver
            assert timeout == 60

        def until(self, condition, message=""):
            result = condition(driver)
            if not result:
                raise TimeoutException(message)
            return result

    with patch("ingestion.bypassCollector.actions.collectPopupProfilesAction.WebDriverWait", ImmediateWait), \
         patch.object(action, "_visible", return_value=[]), \
         patch.object(action, "_find_link", return_value=links[0] if links else None), \
         patch.object(action, "_ready_profile", return_value=profile), \
         patch.object(action, "_single_visible", return_value=MagicMock()), \
         patch("ingestion.bypassCollector.actions.collectPopupProfilesAction.SaveHtmlAction") as saver:
        assert action.execute(config, context, engine) is expected

    if expected:
        saver.assert_not_called()
        assert context["popup_collection"] == {"expected": count, "collected": count}
        snapshots, container_id = driver.execute_script.call_args.args[1:]
        assert len(snapshots) == count
        assert container_id == config["container_id"]
    else:
        assert "popup_collection" not in context
        profile.get_attribute.assert_not_called()


@pytest.mark.parametrize("save_result", ["saved", "false", "exception"])
def test_discovery_timeout_captures_diagnostics_without_replacing_primary_output(
    tmp_path, caplog, save_result,
):
    config, = [a for a in WATCHLIST_CONFIGS["SC_PH_INCUMBENT_JUSTICES"]["bypass_config"]["actions"]
               if a["action"] == "collect_popup_profiles"]
    config = {**config, "minimum_count": 14}
    engine = MagicMock()
    driver = engine.sb.driver
    driver.current_url = "https://sc.judiciary.gov.ph/incumbent-justices/"
    driver.title = "Incumbent Justices"
    driver.execute_script.return_value = "complete"
    engine.getHtml.return_value = "<html><body>Incomplete popup listing</body></html>"
    links = [MagicMock() for _ in range(14)]
    for index, link in enumerate(links):
        link.get_dom_attribute.return_value = f"popup-{index % 13}"
    driver.find_elements.return_value = links
    context = {"source_name": "SC_PH", "list_name": "SC_PH_INCUMBENT_JUSTICES",
               "outputDir": tmp_path, "savedFile": "primary.html"}
    original_context = dict(context)

    class DiscoveryTimeout:
        def __init__(self, current_driver, timeout):
            assert current_driver is driver
            assert timeout == 60

        def until(self, condition, message=""):
            assert condition(driver) is False
            assert condition(driver) is False
            raise TimeoutException(message)

    from ingestion.bypassCollector.actions.saveAction import SaveHtmlAction

    with patch("ingestion.bypassCollector.actions.collectPopupProfilesAction.WebDriverWait", DiscoveryTimeout), \
         patch.object(SaveHtmlAction, "execute", autospec=True,
                      side_effect=SaveHtmlAction.execute if save_result == "saved" else
                      OSError("diagnostic disk failure") if save_result == "exception" else None,
                      return_value=False) as save:
        with caplog.at_level("INFO", logger="ingestion.bypassCollector.actions.collectPopupProfilesAction"):
            assert CollectPopupProfilesAction().execute(config, context, engine) is False

    assert context == original_context
    save.assert_called_once()
    diagnostic_context = save.call_args.args[2]
    assert diagnostic_context is not context
    discovery_messages = [r.getMessage() for r in caplog.records
                          if r.getMessage().startswith("Popup discovery: matched=")]
    assert len(discovery_messages) == 1
    assert "matched=14 unique=13 required=14" in discovery_messages[0]
    assert "Popup discovery timed out:" in caplog.text
    assert driver.current_url in caplog.text
    assert "ready_state=complete" in caplog.text
    assert "Popup collection failed" in caplog.text
    snapshots = list(tmp_path.glob("SC_PH_SC_PH_INCUMBENT_JUSTICES_popup_discovery_*.html"))
    if save_result == "saved":
        assert len(snapshots) == 1
        assert snapshots[0].read_text(encoding="utf-8") == engine.getHtml.return_value
        assert diagnostic_context["savedFile"] == str(snapshots[0])
    else:
        assert snapshots == []
    if save_result == "exception":
        assert "Could not capture popup discovery diagnostics" in caplog.text
