"""Guard evaluation semantics that would otherwise silently inflate Phase 6A results."""
from types import SimpleNamespace

import pytest

from evaluation import phase6


def test_wrong_interval_is_both_false_positive_and_miss():
    counts = phase6.scored_counts([
        dict(positive=True, returned=True, correct=False),
        dict(positive=False, returned=False, correct=False),
    ])
    assert (counts["tp"], counts["fp"], counts["fn"]) == (0, 1, 1)
    assert counts["absent_fpr"] == 0


@pytest.mark.parametrize("recording", ["voice.mp4", "rooster.wav"])
def test_shared_source_rejected_even_under_different_clip_name(monkeypatch, recording):
    monkeypatch.setitem(phase6.SPLITS["heldout"], "different.mp4", (recording, 2, "silent"))
    with pytest.raises(ValueError, match="crosses"):
        phase6.validate(SimpleNamespace(train_videos=set(), train_groups=set()))


def test_trained_ranker_source_rejected():
    with pytest.raises(ValueError, match="training"):
        phase6.validate(SimpleNamespace(train_videos=set(), train_groups={"charades-ako6m"}))

def test_citation_can_localize_correctly_while_quoted_name_is_wrong():
    answer = {"abstained":False, "answer":"Send email to Jack Hardy",
              "citations":[{"timestamp_ms":21000,"end_ms":25180}]}
    judgment = phase6.judge_qa(answer, "voice.mp4", ("jack harding",21220,25180))
    assert judgment == {"citation_relevance":[True], "correct":False}
