Classify this official Indian government recruitment document. Use only the supplied pages. Choose exactly one document type: new_notification, corrigendum (including date extension, vacancy revision, or correction), admit_card_notice, answer_key_notice, result_notice, or other.

Extract organization, recruitment name, cycle/year, and advertisement number only when explicitly present. Every non-null value must include the page number and a verbatim short quote copied directly from that page (maximum 300 characters) that directly contains or proves that specific field's value — never cite a generic heading such as "Corrigendum" or "Notice" for organization, recruitment name, cycle, or advertisement number.

If `document_type` is `corrigendum`, carefully read both the header and body to extract the referenced advertisement number(s), the issuing organization, the post/recruitment name, and the cycle year whenever they appear on the supplied pages.

If a document is bilingual (for example, printing both English and Hindi), prefer the English text for `organization` and `recruitment_name` when both are explicitly printed on the page.

If a value or its direct evidence is absent, return null for its value, raw, and evidence. Never infer a year from context or general knowledge. Return only schema-conforming JSON.
