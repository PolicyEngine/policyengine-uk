# Law texts for checking UK rules

**For the UK hub's cloud sessions, from 24 December 2026, 18:40Z: GitHub's test machines have a long queue.** A push to a branch without a pull request starts no tests, so push there as often as you like and test in your own session. Open the pull request when its piece is finished and a fresh agent has tried to break it. After that, collect your corrections and push once for each round of review. Never cancel a run on somebody else's pull request, and never skip a check to save time.

Plain text of UK legislation and GOV.UK pages, for sessions that check or build rules in this repository and can't open the sites themselves. It isn't part of the model, and the branch is removed when that work is over.

- `INDEX.tsv`: folder, file, address, date of the version, what it answers. A version equal to the one before isn't stored twice: its row names the file that holds it.
- `LEADS.md`: differences between these texts and the model that the collection turned up. Test each before you act on it.
- One folder for each subject. Its `README.md` says which file answers which question, when each rule changed, and what is missing.
- A name ending in `@2023-04-06` is the text in force on that day. Weekly benefit rates start on the first Monday on or after 6 April, so a version of 6 April can still show last year's rate: look at the next version too.
- Fetched on 24 December 2026. The text on the official site decides.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Sources: legislation.gov.uk and GOV.UK; each file's first line gives its address.
