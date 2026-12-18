# How to test invoice review

## Queue and case navigation

Open Cases as Accounts Payable. Blocked invoices should come first, with the earliest due date first within each group. Select Supplier or Due twice to reverse the sort order. Select Priority to restore the initial order.

Search for a supplier, invoice or order. Combine a status filter with Assigned to me, then open a case and use the Cases link to return. Check that the search, filters and sort order are intact.

On RE-1042, check that the invoice shows the last four digits of the IBAN and that the order has no account on file. The reason and the callback action should appear together. The [original prototype](review-case.html) illustrates the three sample cases.

## Language and feedback

Compare a bank outage with a payee mismatch. A reviewer should be able to tell which case needs another check and which one requires a hold in the ERP. Change the draft and verify that the history retains the earlier review without applying it to the new account.

Use English source messages and the German catalog. Keep identifiers, legal names, amounts, external references and submitted values independent of language. Translate form labels, status descriptions, validation feedback and in-product help. Switching languages should preserve the current page. Save work before switching because open form fields are not submitted by the language button.

## Accessibility and responsiveness

Target [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/). Use at least 4.5:1 contrast for normal text and 3:1 for large text and meaningful controls. Pair status colors with text. Maintain visible focus, a skip link, logical heading order, labeled controls, error announcements and keyboard operation. Aim for 44 CSS pixel touch targets. Let long names and references wrap. Avoid horizontal page scrolling on narrow screens.

Test the queue, case, callback, second review, help and operations pages with keyboard, zoom, forced colors and a screen reader. Test at 320 and 360 CSS pixels as well as desktop. Check both languages. Use automated accessibility checks on representative browser flows. Record remaining manual checks separately. Keep the parser off the request path and show queued, failed, empty and retry states.

## Built-in help

Search for F04, then for a phrase in the callback guide. Both searches should return the same instructions without an internet connection. Verify that the expected IBAN is absent from both the rendered callback form and its HTML. The contact must supply the account details independently.

## Usability acceptance

Observe five representative users without coaching. At least four should identify the most urgent case and next step within 30 seconds. Verify that they can distinguish missing evidence from a mismatch, use an independent contact, recover from stale data, identify the latest draft and find the journal. Record errors, time, help requests and interpretation of the payment boundary. Rework any flow that suggests a payment was initiated.
