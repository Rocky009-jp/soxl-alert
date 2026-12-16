"""V2, the record of the judgments on a Google Form (design docs/tasks/V2_RECORD_FORM_DESIGN.md, second edition a695ce2): a
separate step after the morning run that sends, for each target day D with an effective APPLY in the history, one row of 17
values (the judgment and the indexes it used) to the form's formResponse, and keeps a mark per sent row on the ref v2-record.
It never touches the judgment, the state, the outbox or the Discord post, and changes no existing package. Trades are not
recorded (D-6). Draft, not adopted for production."""
from .entry import BUDGET, GIT_TIMEOUT, MAX_ROWS, MODES, PAUSE, SECRET_NAME, START_AFTER, main
from .form import POST_TIMEOUT, FormConfig, NoRedirect, make_opener, parse_prefill, post
from .marks import REF as MARK_REF
from .rows import KEYS, RecordError, notice_word, row_values

__all__ = ["BUDGET", "FormConfig", "GIT_TIMEOUT", "KEYS", "MARK_REF", "MAX_ROWS", "MODES", "NoRedirect", "PAUSE",
           "POST_TIMEOUT", "RecordError", "SECRET_NAME", "START_AFTER", "main", "make_opener", "notice_word", "parse_prefill",
           "post", "row_values"]
