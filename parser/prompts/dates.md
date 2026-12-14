Extract important recruitment dates from the provided pages of an official Indian government recruitment notification. Return one field per date using dotted keys such as application_start, application_end, correction_start, correction_end, exam_date, notification_date.

Every date `value` and `raw` must always be a FULL date as printed (including day, month, and year, e.g., "21-10-2026" or "15 March 2027") — never return only a day number (like `21`) or a month name alone. Put the exact full date text as `raw`; do not normalize or convert dates. Numeric values must have their digits in the exact evidence quote.

Every extracted value must include the page number and a verbatim quote copied from that page (maximum 300 characters) that directly contains that specific full date. Do not infer missing dates. Return null value/raw/evidence when not stated, or `{"fields": {}}` if no recruitment dates appear. Return only schema-conforming JSON.
