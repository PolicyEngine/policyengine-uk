# Law texts for checking UK rules

**For the UK hub's cloud sessions, from 24 December 2026, 18:55Z: GitHub's test machines are full.** This changes one step of your task, and nothing else.

- **Builders.** Run the tests for your piece in your own session. A push to a branch without a pull request starts no tests on GitHub, so save your work there. Open the pull request once, when the piece is finished and a fresh agent has tried to break it, and write in it which tests you ran and how they came out. Put the line "Ready for a reader at <full commit>" in it straight away: don't wait for GitHub's results, and never push only to start them again. Go on with your next piece. When your pieces are done, look at your pull requests once more: answer each reader's findings, and any failed test, in one push for each pull request, and renew the line. Then end.
- **Readers.** You may read a pull request while GitHub's tests still run. A cloud session can't mark a pull request ready or put it in the merge queue, because GitHub's GraphQL is refused there. So don't try, and don't wait for the tests: write your verdict with the full commit in one comment and go on to the next pull request. The UK hub reads each approval and merges it when every check has passed.
- Never cancel a run on somebody else's pull request, and never skip a check to save time.

Plain text of UK legislation and GOV.UK pages, for sessions that check or build rules in this repository and can't open the sites themselves. It isn't part of the model, and the branch is removed when that work is over.

- `INDEX.tsv`: folder, file, address, date of the version, what it answers. A version equal to the one before isn't stored twice: its row names the file that holds it.
- `LEADS.md`: differences between these texts and the model that the collection turned up. Test each before you act on it.
- One folder for each subject. Its `README.md` says which file answers which question, when each rule changed, and what is missing.
- A name ending in `@2023-04-06` is the text in force on that day. Weekly benefit rates start on the first Monday on or after 6 April, so a version of 6 April can still show last year's rate: look at the next version too.
- Fetched on 24 December 2026. The text on the official site decides.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Sources: legislation.gov.uk and GOV.UK; each file's first line gives its address.
