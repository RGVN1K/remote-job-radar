# How the answers will be judged

Written on 24 December 2026, before any ad was labelled and before any rule existed.

**Question.** Should this ad be shown to me?

**Labels.** I label 150 ads by hand: can the job be done from Istanbul, which field is it, may a junior apply.

**An ad fits when** the place is not "no", the field is not "other" and the level is not "no". "Unclear" counts as fitting: I would rather open such an ad and look.

**Cost.** Missing a fitting ad costs 10. Showing an ad that does not fit costs 1. In other words, I accept looking at up to 10 useless ads to avoid missing one.

**Main number.** The average cost per ad, weighted back from the three groups of the sample to all ads. Next to it: the share of fitting ads that were found, and the share of shown ads that fit.

**Compared with**

1. showing every ad
2. showing no ad
3. a simple search: a junior word in the title and a place in Turkey, EMEA or worldwide
4. rules written in Python (step 5)
5. a language model (step 6)

**Development and test.** 50 ads are for writing rules and prompts. 100 ads are locked. Each finished method is run on them once, and nothing is changed afterwards.

**What this can't show.** One person labelled the ads, and they come from a limited list of companies. There will be few fitting ads in the test part, so the uncertainty will be reported with the result.
