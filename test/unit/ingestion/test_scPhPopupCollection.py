"""Exercise the configured Supreme Court popup limits without a live browser."""

from unittest.mock import MagicMock, patch

import pytest

from ingestion.bypassCollector.actions.collectPopupProfilesAction import CollectPopupProfilesAction
from pipelines.watchlistConfigs import WATCHLIST_CONFIGS


pytestmark = pytest.mark.unit


@pytest.mark.parametrize("count,expected", [(13, False), (14, True), (15, True)])
def test_configured_collection_accepts_fourteen_or_more_profiles(count, expected):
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
                raise TimeoutError(message)
            return result

    with patch("ingestion.bypassCollector.actions.collectPopupProfilesAction.WebDriverWait", ImmediateWait), \
         patch.object(action, "_visible", return_value=[]), \
         patch.object(action, "_find_link", return_value=links[0]), \
         patch.object(action, "_ready_profile", return_value=profile), \
         patch.object(action, "_single_visible", return_value=MagicMock()):
        assert action.execute(config, context, engine) is expected

    if expected:
        assert context["popup_collection"] == {"expected": count, "collected": count}
        snapshots, container_id = driver.execute_script.call_args.args[1:]
        assert len(snapshots) == count
        assert container_id == config["container_id"]
    else:
        assert "popup_collection" not in context
        profile.get_attribute.assert_not_called()
