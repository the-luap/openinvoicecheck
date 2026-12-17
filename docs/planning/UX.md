# User experience requirements

## From queue to decision

Accounts Payable starts with exceptions sorted by urgency and due date. Each row shows supplier, invoice, amount, due date, owner, status and the main reason. Preserve the active filter when users return from a case. Support search, ownership and closed-case lookup.

A case brings the order, supplier, document, account and current draft together. Lead with the blocking reason and next permitted action. Show expected and observed data with sources and timestamps. Keep the history visible and group secondary actions separately. The [interactive prototype](review-case.html) demonstrates three states with synthetic data.

## Language and feedback

Use a verb and an object for actions. Describe what changed and how to recover. Distinguish an unavailable check, an unknown answer and a contradiction. Keep the effect on the external ERP explicit. Clear prior evidence on a material change and keep the old version in history.

Use English source messages and the German catalog. Keep identifiers, legal names, amounts, external references and submitted values independent of language. Translate form labels, status descriptions, validation feedback and in-product help. Switching languages should preserve the current page. Save work before switching because open form fields are not submitted by the language button.

## Accessibility and responsiveness

Target [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/). Use at least 4.5:1 contrast for normal text and 3:1 for large text and meaningful controls. Pair status colors with text. Maintain visible focus, a skip link, logical heading order, labeled controls, error announcements and keyboard operation. Aim for 44 CSS pixel touch targets. Let long names and references wrap. Avoid horizontal page scrolling on narrow screens.

Test the queue, case, callback, second review, help and operations pages with keyboard, zoom, forced colors and a screen reader. Test at 320 and 360 CSS pixels as well as desktop. Check both languages. Use automated accessibility checks on representative browser flows. Record remaining manual checks separately. Keep the parser off the request path and show queued, failed, empty and retry states.

## Built-in help

Show a short explanation at the point of action. Give each external task an identifier, owner, independent source, sequence, acceptance check and failure path. Keep guides usable without a network connection. Ask the contact to state the details during callbacks and leave expected account fields blank. Never present an external payment as completed on the strength of a local review.

## Usability acceptance

Observe five representative users without coaching. At least four should identify the most urgent case and next step within 30 seconds. Verify that they can distinguish missing evidence from a mismatch, use an independent contact, recover from stale data, identify the latest draft and find the journal. Record errors, time, help requests and interpretation of the payment boundary. Rework any flow that suggests a payment was initiated.
