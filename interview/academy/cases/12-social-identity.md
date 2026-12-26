---
id: CASE-12
title: Social network: six active people, but only three exist
area: Social media
minutes: 75
visual: case12
labs: sql/84_case_social.sql, python/cases/rules_3.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-12/EVIDENCE.md
summary: People read without signing in, and use several devices. Who was it? And how many likes does a post have if it also has comments?
---
## Phase 1
A social network reports 100 million active people a month to its investors. (An invented number.) An internal team counts 71 million. The difference is people who aren't signed in, on several devices. The finance director asks which number they may sign.

What do you ask, and why isn't this just a technical question?

### Answer
**Because it's published.** A number for investors needs a definition that's written down, applied the same way each time, and can be checked. A change has to be explained.

| Question | Why |
|---|---|
| Does somebody who isn't signed in count as a person? | The entire difference |
| What's "active": opening, scrolling, reacting? | Background updates open the app too |
| How are bots and fake accounts handled? | They're never 0, so give an estimate |
| What about shared devices, such as a family tablet? | One device, three people |
| How long may we store the link from device to person? | Consent and law |

**My proposal:** the official number is *signed-in accounts with at least one real action*. It's the smaller one, and it can be proven. "Devices without sign-in" is a second line, and the two aren't added.

**Assigning anonymous actions** to people is useful internally, for example for recommendations. It's an estimate and must not enter the official number.

**Engagement** (reactions, comments, shares) is counted per post and per author.

**Reconciliation:** accounts in our table equal those in the account system. **Privacy:** only link a device to a person if they've agreed. Deleted accounts disappear from everything (DE-22).

## Phase 2
Design the model. Then handle this: **on one tablet, first Ben is signed in, then nobody, then Cleo.** Whose are the actions in between?

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_action` | one action | Device always, account if signed in |
| `fact_reaction`, `fact_comment` | one reaction, one comment | Two facts, not one |
| `fact_follow` | one person follows another, from–to | A relation with a direction |
| `bridge_device_account` | device, account, from–to, **method** | "Signed in" or "assumed" |
| `dim_account`, `dim_post` | | |

**The complication:** a simple mapping "device → account" fails, because there are two accounts. It needs *time*. The rule: an anonymous action belongs to the account that was last signed in on this device. If there was none before, to the first one afterwards.

That's a rule and not the truth. So each assignment stores its method. Whoever wants only certain facts filters on "signed in".

**A limit for safety:** devices with many accounts, such as in a library or an internet café, aren't assigned at all. Otherwise, one person receives the reading history of fifty others. With recommendations that's more than embarrassing.

**Direction:** "Ana follows Ben" is one row. Friendship is two rows, or one with a fixed order of the ids. Mixed up, all counts are double.

## Phase 3
Write the number of active people, and the engagement per post. Post X1 has three reactions and two comments. Show the obvious mistake for both.

### Answer
**Count the account, or else the device:**

{{table:84_case_social:wrong_active}}

Ana was active on D1 *before* and *after* signing in. She's counted as "ana" and as "D1".

**First assign, then count:**

{{sql:84_case_social:stitched}}

{{table:84_case_social:stitched}}

On D3, the action at 10:30 goes to Ben, and the one at 12:30 to Cleo. D4 stays unknown.

{{table:84_case_social:active}}

Three people and one unknown device. Not six.

**Engagement, with both tables joined:**

{{table:84_case_social:wrong_engagement}}

3 × 2 = 6, for both. `count(distinct …)` would repair the reactions, but not the comments: Ben wrote two, and they'd become one.

**Correct: below each other and not beside each other.**

{{sql:84_case_social:engagement}}

{{table:84_case_social:engagement}}

`people` counts how many different people reacted in any way. It's a better measure than the sum, since one person with 50 comments isn't a success.

## Phase 4
Actions arrive late, and a sign-in may be delivered after the actions that follow it. Write the assignment for a device. What happens if somebody objects to being linked?

### Answer
{{py:python/cases/rules_3.py:stitch}}

All actions of a device go in, and the entire device is calculated again. A late sign-in therefore changes the assignment of earlier actions, as it should.

**A consequence:** the number of active people for a day can still change for some days. The official number doesn't have this problem, as it only uses signed-in actions.

**In production:** not from the beginning of time, but with a stored state per device (last known account) and a window of a few days for late events.

**Objection or deletion:**
1. The account's links are deleted from the bridge.
2. Its assigned actions become anonymous again: `person` is empty.
3. A marker prevents the next calculation from making the link again. Without this marker, the job would restore everything the next night. That's the most common mistake here.

**Bots:** a device with 10,000 actions an hour is marked before the count. The marker is stored with a reason, since each rule also hits some real people.

## Phase 5
3 million actions have to be assigned to the last sign-in on the device. The first version joins each action to **all earlier** sign-ins, and takes the latest. Five devices are used by thousands of people. What happens, and what's better?

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Join to all earlier sign-ins | {{CASE-12:1_join_all_earlier_logins:median}} | {{CASE-12:1_join_all_earlier_logins:task_s}} | {{CASE-12:1_join_all_earlier_logins:input_bytes}} | {{CASE-12:1_join_all_earlier_logins:shuffle_write}} |
| Last value in order | {{CASE-12:2_last_value_in_order:median}} | {{CASE-12:2_last_value_in_order:task_s}} | {{CASE-12:2_last_value_in_order:input_bytes}} | {{CASE-12:2_last_value_in_order:shuffle_write}} |

**The join** produces {{CASE-12:1_join_all_earlier_logins:rows_BroadcastHashJoin}} rows from 3 million actions. For an ordinary device it's a few per action. For the five shared devices it's hundreds. The work grows with the *square* of the actions per device.

**The window** sorts the actions of a device once and carries the last sign-in along. Each row passes through once.

`last_value(member, true)` skips empty values. In SQL standard notation, that's `IGNORE NULLS`.

**The window has its own problem:** all actions of a device go to *one* task. With a device that has 100 million actions, that's a very long one. Then: treat shared devices separately, or exclude them. They shouldn't be assigned anyway (Phase 2). So here the *business rule* also solves the performance problem.

That's often the case. Before spending a day on salting a hot key, ask what this key *is*. Often it's an empty value, a test account or a bot.

## Phase 6
Design a page for authors ("creators"). They look at it several times a day, and they quickly notice if a number falls.

### Answer
**Per post:** people reached, reactions, comments, and *share of the people reached who reacted*. Beside it: compared with your last ten posts at the same age. A post that's one hour old isn't compared with one that's a week old.

**Numbers that fall** destroy trust. They fall if bots are removed, or people delete their reactions. So: explain it ("12 reactions from removed accounts"), and round large numbers so that small corrections aren't visible.

**Live and final:** the counter is an estimate from the stream. After a day, the exact number replaces it. If both differ by more than 1%, that's an alarm for us.

**Privacy:** authors see numbers, and no list of anonymous readers. Countries with fewer than a certain number of readers are combined under "other".

**For investors** there's a separate, frozen report, once a quarter, with the definition as the first sentence. It's never generated from a live dashboard.

## Phase 7
A known author complains: "Yesterday my post had 2.1 million reactions, today it's 1.4 million." Other authors confirm it. Internally, everything is green. What do you do?

### Answer
1. **What's right, 2.1 or 1.4?** Count this post in the raw reactions, minus withdrawn ones. That takes a few minutes and determines everything else.
2. **If 1.4 is right:** yesterday was too high. 1.5 times: did a stream restart and count some reactions again? Counters with "+1" aren't safe against repeats.
3. **If 2.1 is right:** something is missing. A partition, a region, or an exact calculation that ran before all data was there.
4. **If accounts were removed:** a clean-up of bots in the night. Then 1.4 is right, *and* it should have been announced.
5. **Limit it:** freeze the displayed counters at the last good state, while we search.
6. **Communicate** with authors, honestly and with a time. They earn money with these numbers.
7. **Repair:** calculate affected posts again from the raw data.
8. **Prevent:** a counter is a *set* of reactions with keys and not a sum of +1. Compare the stream with the exact count each hour on a sample. Removing bots is announced to the support team.

## Phase 8
Defend it. "The competition counts devices too. With the small number we look bad. Can't we combine it? And would a graph database be better for a social network?"

### Answer
- **The large number:** publish it if you like, but with its true name: "devices per month". Calling devices "people" in a document for investors can become a legal problem. I wouldn't sign it, and I'd put my reasons in writing.
- **Changing the definition:** once, with both numbers side by side for four quarters. Never without saying so.
- **Estimating people** from devices (with a factor, checked by surveys) is a recognised way. Then it's an estimate with a range, and the method is published.
- **Graph database:** good for "friends of friends" while the page is loading. For counting likes, retention and revenue, it's the wrong tool. Two hops with columns and joins are fine for most analyses.
- **Limits of assignment:** a rule can't know who's holding the tablet. I'd measure it: hide some known sign-ins, let the rule guess, and count the errors. Without this rate, nobody should build on it.
- **Scaling:** a famous author has 50 million followers. Distributing each post to all of them in advance is expensive, so the application does this only for normal accounts. For analysis, it's a hot key to treat separately.

## Cards
- Q: [Trap] count(distinct coalesce(account, device)): what's wrong? | A: A person counts twice if they act before and after signing in, or on two devices.
- Q: [Technique] Who do you assign an anonymous action to? | A: To the account last signed in on that device; if there was none, to the first one afterwards. Store the method.
- Q: [Trap] Post joined to reactions and comments. What do the counts show? | A: The product of both. Put them below each other with union all.
- Q: [Performance] For each event, the last sign-in before it: join or window? | A: A window with last_value ignoring nulls. The join grows with the square of events per device.
- Q: [Privacy] A person objects to being linked. What's often forgotten? | A: A marker, so that the next calculation doesn't make the link again.
- Q: [Reporting] May an estimated number of people be published as active accounts? | A: No. Name what was counted, or publish the estimate with its method.
- Q: [Reliability] Why isn't a counter with +1 safe? | A: A repeated event counts twice. Store a set of keys and count that.

## References
- [Spark: window functions, IGNORE NULLS](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
- [DuckDB: window functions](https://duckdb.org/docs/stable/sql/functions/window_functions)
- [GDPR, article 17: right to erasure](https://gdpr-info.eu/art-17-gdpr/)
