from qc_pdf.analyzer import _build_features, _detect_widow_orphan


def test_feature_builder_basic_metrics():
    text = "Page 1\nThis is a sample paragraph with 10 words total."
    f = _build_features(text, page_index=1)

    assert f.page_index == 1
    assert f.word_count >= 10
    assert f.char_count == len(text)
    assert f.line_count == 2


def test_widow_orphan_detector_flags_short_last_line():
    text = "This is a long line of body text for the paragraph\nAnother good line here\nalone"
    assert _detect_widow_orphan(text) is True
