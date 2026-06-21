from libi.scoring import score_submission


def test_dual_readability_cannot_be_hidden_by_one_strong_reading():
    record = {
        "human_review": {
            "tamil_readability": 5,
            "latin_readability": 1,
            "style_fidelity": 5,
            "stroke_naturalness": 5,
        }
    }
    result = score_submission(record)
    assert result["eligible"] is False
    assert result["minimum_human_readability"] == 0.2
