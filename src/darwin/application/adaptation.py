"""One bounded, explicitly authorized synthetic adaptation demonstration."""

from darwin.adaptation.contracts import Request
from darwin.adaptation.engine import run_research
from darwin.phase3 import choose_champion
from darwin.scenarios import Scenario, make_scenario


def execute(config, output):
    scenario = Scenario(
        name="phase9-adaptation",
        seed=config["seed"],
        train_size=6000,
        validation_size=2000,
        evaluation_size=11000,
    )
    frame, _ = make_scenario(scenario)
    champion, metadata = choose_champion(frame, scenario)

    def at(index):
        return frame.timestamp.iloc[index].isoformat()

    family = metadata["model_id"]
    choice = config.get("strategy", "full")
    strategy = choice + "_" + family if choice in {"full", "recent"} else choice
    request = Request(
        champion_id=metadata["model_version"],
        operator=config["operator"],
        authorization_reason=config["reason"],
        trigger_source="operator",
        mode="offline_research",
        historical_end=at(7999),
        fit_cutoff=at(14499),
        requested_at=at(14499),
        calibration_cutoff=at(15499),
        threshold_cutoff=at(16499),
        comparison_cutoff=at(18499),
        permitted_strategies=("none", strategy),
        train_budget=config.get("train_budget", 1),
        evaluation_budget=config.get("evaluation_budget", 2),
        seed=config["seed"],
    )
    return run_research(
        request,
        frame,
        champion,
        family,
        metadata["threshold_selection"]["threshold"],
        request.comparison_cutoff,
        output,
    )
