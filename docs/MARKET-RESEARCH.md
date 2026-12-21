# Market research

Status on 21 December 2026. This page combines desk research with what we learned from four interviews at three workplaces. The interview records are private and are not in this repository. This page gives only combined findings: no names, no workplaces and no details that could identify anyone.

**Read this first.** We have no customer, no pilot, no partner and no confirmed price. Nobody we spoke to offered a trial, a date or a budget. The market figures below are **ceilings at an assumed price**, not forecasts. Every figure has a source and a date. Anything marked **Assumption** is ours and has not been tested with a buyer.

## Contents

- [What we know](#what-we-know)
- [Method](#method)
- [1. Competitors and alternatives](#1-competitors-and-alternatives)
- [2. Target segment](#2-target-segment)
- [3. Market size: TAM, SAM and SOM](#3-market-size-tam-sam-and-som)
- [4. Pricing and business model](#4-pricing-and-business-model)
- [5. What the interviews told us](#5-what-the-interviews-told-us)
- [Laws and regulations](#laws-and-regulations)
- [A second country](#a-second-country)
- [Running the AI on the organisation's own server](#running-the-ai-on-the-organisations-own-server)
- [Risks](#risks)
- [Not found, and what only a buyer can answer](#not-found-and-what-only-a-buyer-can-answer)
- [Sources](#sources)

## What we know

1. **Long leaves are guaranteed by rule in Bangladesh.** Maternity leave under the Labour Act rose from 112 to 120 days in April 2026. Banks give six months. Bank branch staff must take 10 uninterrupted days of leave every year. No rule we found asks an employer to record who holds which duty during a leave.
2. **Our first market is small.** If every person in Bangladesh's banks and microfinance institutions were covered at our assumed price, the ceiling would be about **Tk 16.1 crore (about US$1.29 million) a year**. Bangladesh is where we start and prove the product, not where it grows.
3. **The interview-and-handover idea is not new.** Several AI tools write handover documents. Our difference is elsewhere: rules that check whether a cover plan can work, and a return that cannot close until the employee agrees to any lasting change. We did not find a rival with these, but a search cannot prove that none exists.
4. **Our approval design does not fit the workplaces we heard from.** In all three, one senior person approves and nobody checks how the work is split. Shetu needs a second approver (today, HR).
5. **Data must stay inside some organisations.** Two of three workplaces said some information must stay inside. One rules out cloud AI completely. Shetu can run on a local model, but the small one we tested found far fewer hidden duties.
6. **Where everyone does similar work, handover is easy.** Shetu fits best where roles differ.
7. **HR software costs about Tk 60 to 220 per employee per month.** That is from listed prices. We found no Bangladeshi tool that hands over duties one by one.
8. **There is no evidence of demand yet.** Willingness to pay, who holds the budget, and how often long leaves happen are all unknown.

## Method

| Step | What we did |
|---|---|
| Competitors | Read rivals' and HR vendors' own pages. Nothing was tested hands-on, so vendors' claims are marked as theirs |
| Target segment | For each candidate customer: who they are, what they want and fear, when the need arises, where they can be reached, and why they would act |
| What people say they want | Google's search suggestions for handover terms (16 December 2026) |
| What people actually do | Interviews about real past leaves, asked before Shetu was shown. Interest after a demo does not count as demand |
| Market size | Official staff counts multiplied by an assumed price, shown as ceilings |
| Pricing | Listed prices of HR software in Bangladesh and of handover tools abroad |

The segment questions and the "what they say against what they do" test are adapted from Adam Erhart, *How To Do Market Research (Market Research 101)*, YouTube, 2022.

## 1. Competitors and alternatives

| Alternative | What it does | Price | What it does not do, from its own pages |
|---|---|---|---|
| Word or Excel handover template | A list the employee writes | Free or a small one-off price | Nothing checks it, and nothing happens at return |
| HR software in Bangladesh (MiHCM, PeopleDesk, PiHR, HR Sheba, Boxento and others) | Leave requests, approvals, balances; some name a replacement | About Tk 60 to 220 per employee per month | No duty-by-duty handover found in any of them |
| [Flamekeeper](https://www.useflamekeeper.com/) | AI drafts handover documents and flags gaps; lists extended leave as a use case | Not published | No check of whether a cover plan can work; no return step found |
| [Handov](https://www.handov.io/) | Manager-approved handovers, including parental leave; shows unowned items | Not published; early access | No employee agreement at return mentioned; English and French |
| [LEIA](https://www.leia.health/work) | AI leave and return plans for parental leave, with prompts to managers | Not published | No agreement or blocking step at return mentioned |
| [SkillPass](https://www.skillpasspro.com/en/) | AI interview that writes a handover when someone resigns | US$39 per handover | Built for people leaving, not for people returning |
| A general chatbot | Writes a handover note from what it is told | Low | Cannot refuse an unsafe plan or keep the record |

**What people search for.** Google suggests "maternity leave handover template" and its Excel and Word versions, so people look for templates, not software. "Leave management software bangladesh" returned no suggestions. Neither result says how many people search.

**Positioning.** Handover tools write a document and stop. Shetu checks the cover plan, keeps the person on leave undisturbed, and guards the return. HR software records that someone is away; Shetu holds the duties beside it.

## 2. Target segment

| Segment | Size | Fit | Doubt |
|---|---|---|---|
| **Banks** | 212,427 staff in 61 scheduled banks (Dec 2025) | Roles differ; signing limits; six months of maternity leave; 10 days of mandatory leave a year | Slow buying; rules on where data may be kept |
| **Microfinance institutions** | 234,380 staff in 693 institutions (Jun 2025) | Large; head-office finance roles differ | Most staff are field officers doing similar work, where handover may be easy (our inference) |
| **Universities** | About 34,831 teachers in 174 universities (2025, secondary source) | Long study leave; reachable for a student team | Small budgets |
| **NGOs** | No staff total found | Donor deadlines held by one person (our assumption) | Slow spending (our assumption) |
| Hospitals, garment office staff | Not researched | Unknown | Unknown |

**Choice (a hypothesis).**
- **Main market: banks**, starting with head-office roles that hold signing authority.
- **First pilot: a university department or an NGO finance team**, because they are reachable.

None of our interviews was in a bank, NGO, microfinance institution or university, so this order is untested.

**The bank HR buyer, using the five questions** (assumptions, not interview findings):

| Question | Answer |
|---|---|
| Who | Head of HR or an HR business partner, with internal control and compliance |
| What they want, and fear | Clean audits and keeping trained staff; a missed duty, an audit finding or a dispute at return |
| When the need arises | When a long leave is announced, before an audit, and each mandatory-leave cycle |
| Where to reach them | Professional networks and banking institutes; not yet tested |
| Why they would act | Continuity of work and compliance |

## 3. Market size: TAM, SAM and SOM

- **TAM** (total addressable market): everyone who could buy this kind of product.
- **SAM** (serviceable available market): the part our product and team can actually serve.
- **SOM** (serviceable obtainable market): what we could realistically win in a few years.

| Layer | Basis | Per year |
|---|---|---|
| TAM (stand-in) | Global absence and leave management software, 2026. A market-report firm whose own figures vary slightly. Broader software than Shetu; low trust | About US$1.35 billion |
| SAM: banks | 212,427 staff × Tk 30 × 12 months | About Tk 7.65 crore |
| SAM: microfinance | 234,380 staff × Tk 30 × 12 months | About Tk 8.44 crore |
| **SAM total** | 446,807 staff | **About Tk 16.1 crore (about US$1.29 million)** |
| SOM | No pilot, buyer or price confirmed | **Not estimated.** Any number would be a goal, not an estimate |

The price of Tk 30 per employee per month is an **Assumption**. The exchange rate is Tk 124.74 to US$1 (Bangladesh Bank, 10 December 2026).

## 4. Pricing and business model

| Option | Example | For | Against |
|---|---|---|---|
| **Yearly fee per employee** (current assumption) | Tk 30 per employee per month | Predictable; how HR software is sold here | Paying for everyone when few take long leave |
| Fee per leave | Like SkillPass's US$39 per handover | Easy to start | People avoid using it; small, uneven income |
| Add-on sold through an HR software company | Their price plus ours | Reaches buyers who already pay | They could build it themselves |

**For comparison.** Tk 30 is about a half to a seventh of what full HR software costs here, which seems plausible for an add-on but is untested. A bank of 5,000 staff would pay about Tk 18 lakh a year.

**Running costs.** AI costs looked small in our synthetic evaluation. The cost of one complete real handover has not been measured. A customer who needs AI on their own server also needs a stronger model on better hardware (see below).

**Path.** A free pilot with one team and one planned leave, then a first paid contract. We do not have a pilot yet.

## 5. What the interviews told us

**Who.** Four interviews at three workplaces, December 2026: one employee back from a long leave, one manager and two HR professionals. Each person gave consent and checked the summary of their answers. One person's consent to share their answers was not recorded, so their individual answers are not reported here; they count only in the combined figures. No covering colleague and no corporate office yet. None in a bank, NGO, microfinance institution or university.

| Finding | How many | What it means |
|---|---|---|
| One senior person approves; nobody checks how the work is split | 3 of 3 workplaces | Shetu's second approver does not fit them. The first option, not built, is an approver the organisation names, keeping a second check |
| Some information must stay inside the organisation | 2 of 3 workplaces | A local model is a condition for some buyers |
| Cloud AI ruled out completely; a pilot required before any approval | 1 of 3 workplaces | The strongest data condition we heard |
| Handover was easy where colleagues do similar work | 1 of 3 workplaces | Shetu fits best where roles differ |
| The employee on leave still joined meetings | 1 workplace, HR's view | First report of contact during leave |
| Software used for leave steps only, in one workplace; no system at all in another | 2 of 3 workplaces | Shetu must work alone and beside other software |
| Interest after seeing an example; nobody offered a trial, date or budget | All | Not demand |

**Not yet asked:** how many long leaves a year, whether duties nobody wrote down came to light late, and whether colleagues covering were overloaded.

## Laws and regulations

| Rule | What it says | Source |
|---|---|---|
| Bangladesh Labour (Amendment) Act 2026 | Maternity leave raised from 112 to 120 days (reported as 60 before and 60 after delivery); passed by Parliament on 9 April 2026 | The Business Standard; a law firm's guide. The official gazette text was not read |
| Labour Act, section 50 (as described by a law firm) | Dismissal without sufficient cause close to the birth does not remove the maternity benefit; it does not forbid dismissal | BD Advocacy |
| Bangladesh Bank, June 2015 | Six months of maternity leave for bank staff | The Daily Star |
| Bangladesh Bank BRPD Circular 15, 2018 | 10 uninterrupted days of mandatory leave a year for branch staff | Bangladesh Bank (read in full from the Bangla PDF on 12 December) |
| Bangladesh Bank cloud guideline, 2023 | Customers' financial and other sensitive data may not sit in a cross-border public cloud without the bank's approval. Whether employee handover data counts is not settled | Bangladesh Bank, from summaries |

These rules make long leaves certain. None requires handover software.

**On women in banking.** 2,588 women left or lost banking jobs in 2025, leaving 35,061 (16.5% of bank staff). Reporting links part of that fall to board restructuring, so we do not say it was caused by maternity. Separately, 36% of over 1,200 women applying to BRAC's returnship programme said maternity was why they left their job. That is applicant data, not a national survey; an earlier, smaller cohort gave 25.8%.

## A second country

**India** (not sized).
- The Reserve Bank of India's circular of 9 July 2021 requires bank staff in sensitive positions to take at least 10 working days of leave in one block every year.
- During it, they must have no access to work resources except internal email. That matches Shetu's rule that nothing is sent to someone on leave.
- It applies to commercial, small finance, regional rural and cooperative banks.
- West Bengal is Bangla-speaking.

No other country was researched.

## Running the AI on the organisation's own server

Published Bangla tests show small open models are weak and larger ones (about 27 to 72 billion parameters) far more reliable. Our own synthetic test agrees: a 4-billion-parameter local model found 35% of hidden duties, against 100% for the hosted model.

An organisation that needs its data to stay inside therefore needs a larger model on a server with a GPU. We did not find a reliable price for such a server in Bangladesh.

## Risks

- **No buyer has committed**, and the price is untested.
- **The approval design does not fit single-approver workplaces.**
- **On-premise use needs a stronger model** than the one we tested.
- **Free templates may be good enough** where roles overlap.
- **HR software or the handover tools abroad could add the same checks.**
- **Banks buy slowly** and may build their own.

## Not found, and what only a buyer can answer

**Not found:**
- Share of women staff who take maternity leave each year.
- Official gazette text of the 2026 Act.
- A Bangladeshi HR tool with duty-level handover or a public API.
- Software budgets and procurement times.
- NGO staff total.
- The cost of an on-premise GPU server.

**Only a buyer can answer:** whether anyone will pay, who holds the budget, whether a single senior approver is acceptable, and whether handover is a real pain outside the workplaces we heard from.

## Sources

| Claim | Publisher | Date | Link |
|---|---|---|---|
| 212,427 bank staff; 35,061 women; 2,588 left or lost jobs; six months of maternity leave in all banks | The Business Standard, from Bangladesh Bank's Gender Equity Report | 10 Mar 2026 | https://www.tbsnews.net/bangladesh/womens-employment-banking-sector-drops-2025-1383276 |
| 218,487 in banks and finance companies; 36,080 women | Dhaka Tribune | 11 Mar 2026 | https://www.dhakatribune.com/business/banks/405229/bb-female-employees-in-banking-financial-sectors |
| Part of the fall linked to board restructuring | The Business Standard | 2025 | https://www.tbsnews.net/economy/banking/women-employees-banking-sector-drop-sharply-six-months-heres-why-1239206 |
| 693 microfinance institutions, 234,380 staff | Microcredit Regulatory Authority, Annual Statistics June 2025, table 1.3 | 2025 | https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-mra/2026/7/d99cfa35-73ac-40a2-8cde-0c3617f1c7b2.pdf |
| Maternity leave 112 to 120 days | The Business Standard | 9 Apr 2026 | https://www.tbsnews.net/bangladesh/parliament-passes-labour-bill-layoff-compensation-trade-union-rights-among-key-reforms |
| Section 50 wording, employer records | BD Advocacy (law firm guide) | Reviewed Dec 2026 | https://bdadvocacy.com/guides/maternity-benefit-employer-obligations-bangladesh/ |
| Six months of maternity leave for bank staff | The Daily Star | 2015 | https://www.thedailystar.net/city/news/maternity-leave-bank-staff-now-6-months-1852981 |
| 36% of over 1,200 returnship applicants | Dhaka Tribune | 5 Mar 2026 | https://www.dhakatribune.com/bangladesh/404782/brac%C2%A0bridge%C2%A0returnship%C2%A0program-helps-women |
| Mandatory leave of 10 working days, India | Reserve Bank of India, RBI/2021-22/70 | 9 Jul 2021 | https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12129&Mode=0 |
| ICT security and outsourcing for banks | Bangladesh Bank, ICT Security Guideline v4.0 | 2023 | https://www.bb.org.bd/aboutus/regulationguideline/brpd/jun192023_ictsecurityv4.pdf |
| HR software prices | iBOS (vendor), GreenHR (listing), Boxento (vendor) | 2025 to 2026 | https://ibos.io/best-hrms-software-bangladesh-2026/ , https://www.greenhrbd.com/best-hr-software-companies-in-bangladesh/ , https://boxento.com/pricing-by-country/ |
| Bangla performance of open models | PLOS ONE; arXiv | 2026 | https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0361368 , https://arxiv.org/pdf/2611.26336 |
| Global absence and leave software market | Global Growth Insights | Updated 9 Dec 2026 | https://www.globalgrowthinsights.com/market-reports/absence-leave-management-software-market-104242 |
| Exchange rate | Bangladesh Bank | 10 Dec 2026 | https://www.bb.org.bd/econdata/exchange_rate/exchange_rate_10_12_2026.pdf |
| Handover tools | Vendors' own pages | Dec 2026 | Linked in the competitor table |
| Method | Adam Erhart, *How To Do Market Research (Market Research 101)*, YouTube | 20 Jul 2022 | https://www.youtube.com/watch?v=kFM72UJhW8s |

The university teacher count comes from a secondary summary of national education statistics; we did not read the original.
