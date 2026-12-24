# Law texts for checking UK rules

Plain text of UK legislation and GOV.UK pages, for sessions that check or build rules in this repository and can't open the sites themselves. It isn't part of the model, and the branch is removed when that work is over.

- `INDEX.tsv`: folder, file, address, date of the version, what it answers. A version equal to the one before isn't stored twice: its row names the file that holds it.
- `LEADS.md`: differences between these texts and the model that the collection turned up. Test each before you act on it.
- One folder for each subject. Its `README.md` says which file answers which question, when each rule changed, and what is missing.
- A name ending in `@2023-04-06` is the text in force on that day. Weekly benefit rates start on the first Monday on or after 6 April, so a version of 6 April can still show last year's rate: look at the next version too.
- A folder without a `README.md`, or with files that `INDEX.tsv` doesn't list, is still being collected: fetch the branch again later. Its file names are the address on legislation.gov.uk with dashes, then the date.
- Fetched on 24 December 2026. The text on the official site decides.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Sources: legislation.gov.uk and GOV.UK; each file's first line gives its address.
