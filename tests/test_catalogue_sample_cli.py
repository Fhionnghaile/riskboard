"""Pins the three things a reader relies on without re-deriving them (added 28 Nov 2026, aimed at
mutation-testing survivors):
1. The framework catalogues: exactly the published control ids, every series' first and last id
   valid, the next one invalid. A wrong count would let a fake control id through, or reject a real one.
2. The sample register: the figures quoted in the README and the board paper ($7.55M inherent,
   $1.98M residual, 74% bought down, $120k for the unfunded control) are asserted, so the documents
   can't drift from the model.
3. The terminal board: byte-for-byte against a reviewed golden copy."""
import io, pathlib, contextlib
import pytest
from riskboard import cli, frameworks as fw
from riskboard.sample import build_sample

ISO = {5: 37, 6: 8, 7: 14, 8: 34}
SOC2 = {"CC1": 5, "CC2": 3, "CC3": 4, "CC4": 2, "CC5": 3, "CC6": 8, "CC7": 5, "CC8": 1, "CC9": 2,
        "A1": 3, "C1": 2, "PI1": 5, "P1": 1, "P2": 1, "P3": 2, "P4": 3, "P5": 2, "P6": 7, "P7": 1, "P8": 1}


# ---- 1. catalogues ----------------------------------------------------------------------------
def test_catalogue_sizes_match_the_published_standards():
    assert len(fw.ISO_27001_2022) == 93          # ISO/IEC 27001:2022 Annex A
    assert len(fw.SOC2_TSC) == 61                # SOC 2 TSC 2017 (CC 33, A/C/PI 10, P 18)

@pytest.mark.parametrize("theme,size", ISO.items())
def test_every_iso_theme_boundary(theme, size):
    assert fw.resolve(f"A.{theme}.1") == "ISO/IEC 27001:2022"
    assert fw.resolve(f"A.{theme}.{size}") == "ISO/IEC 27001:2022"
    for bad in (f"A.{theme}.0", f"A.{theme}.{size + 1}"):
        assert not fw.is_valid(bad), bad

@pytest.mark.parametrize("series,size", SOC2.items())
def test_every_soc2_series_boundary(series, size):
    assert fw.resolve(f"{series}.1") == "SOC 2 (2017 TSC)"
    assert fw.resolve(f"{series}.{size}") == "SOC 2 (2017 TSC)"
    for bad in (f"{series}.0", f"{series}.{size + 1}"):
        assert not fw.is_valid(bad), bad

def test_resolve_format_rules():
    assert fw.resolve("  A.8.5 ") == "ISO/IEC 27001:2022"          # surrounding spaces tolerated
    for bad in ("A.9.1", "A.4.1", "xA.8.5", "A.8.5x", "A.8.100", "a.8.5", "CC10.1", "P9.1",
                "PI2.1", "CC6", "", "A.8"):
        assert not fw.is_valid(bad), bad
        with pytest.raises(ValueError, match="unknown framework control id"):
            fw.resolve(bad)


# ---- 2. the sample register's documented figures --------------------------------------------
EXPECTED = {   # risk: (inherent ALE, residual ALE), analytic, exact
    "R1": (1_407_222.2222222222, 49_646.8),
    "R2": (2_862_222.222222222, 625_109.3333333335),
    "R3": (1_122_777.7777777778, 235_783.33333333337),
    "R4": (751_111.1111111111, 480_711.1111111112),
    "R5": (410_833.3333333333, 140_196.875),
    "R6": (998_888.8888888889, 447_502.2222222222),
}

def test_sample_register_shape():
    r = build_sample()
    assert [x.id for x in r.risks] == list(EXPECTED)
    assert [c.id for c in r.controls] == ["MFA", "EDR", "BKP", "DLP", "IAM", "LOG", "VND", "AWR"]
    assert [c.id for c in r.controls if not c.enabled] == ["VND"]
    assert {x.id: x.control_ids for x in r.risks} == {
        "R1": ["MFA", "EDR", "BKP", "AWR"], "R2": ["IAM", "DLP", "LOG"], "R3": ["MFA", "AWR"],
        "R4": ["VND", "LOG"], "R5": ["IAM", "DLP"], "R6": ["LOG", "IAM"]}

def test_sample_register_figures_quoted_in_the_docs():
    r = build_sample()
    for x in r.risks:
        inh, res = EXPECTED[x.id]
        assert r.analytic_inherent_ale(x) == pytest.approx(inh, rel=1e-12), x.id
        assert r.analytic_residual_ale(x) == pytest.approx(res, rel=1e-12), x.id
    inh = sum(r.analytic_inherent_ale(x) for x in r.risks)
    res = sum(r.analytic_residual_ale(x) for x in r.risks)
    assert round(inh / 1e6, 2) == 7.55 and round(res / 1e6, 2) == 1.98      # README / board paper
    assert round((1 - res / inh) * 100) == 74
    assert r.coverage() == 1.0
    assert round(r.control_value("VND") / 1000) == 120                        # "$120k/yr"
    assert [x.id for x in r.top_risks_by_ale()] == ["R2", "R4", "R6", "R3", "R5", "R1"]


# ---- 3. the terminal board, byte for byte ---------------------------------------------------
def test_money_formatting_edges():
    assert cli.money(0) == "$0" and cli.money(999) == "$999"
    assert cli.money(1_000) == "$1k" and cli.money(999_499) == "$999k"
    assert cli.money(1_000_000) == "$1.00M" and cli.money(7_553_055.6) == "$7.55M"

def test_cli_board_matches_the_reviewed_golden_copy():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cli.main()
    golden = (pathlib.Path(__file__).parent / "golden" / "cli-board.txt").read_text(encoding="utf-8")
    golden = golden.replace("\r\n", "\n")   # tolerate a Windows checkout
    assert buf.getvalue() == golden
