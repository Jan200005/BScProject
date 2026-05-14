# Frame codebook v3.1

European populist radical right communication on Twitter, 2022 to 2026.

Theoretical foundation: Mudde (2007); Benford & Snow (2000); Froio & Ganesh (2019); Wodak (2015); Brubaker (2017).

Reliability after v3.1 hand-coding (n=250): primary_frame κ = 0.734, issue κ = 0.636, valence κ = 0.696, secondary_frames Jaccard = 0.663. Antagonist fields were consensus-coded after revision; reported transparently in the methods chapter.

## 1. Coding fields

Each tweet is coded on nine fields:

| Field | Type | Required |
|---|---|---|
| tweet_id | string | always |
| primary_frame | F01 to F19 or null | always |
| secondary_frames | list of 0 to 3 frame codes | always (may be empty) |
| issue | one of 15 controlled values | always |
| primary_antagonist | one of 19 controlled values or null | always |
| secondary_antagonists | list of 0 to 3 antagonist values | always (may be empty) |
| valence | one of 6 controlled values | only when primary_frame is not null |
| confidence | integer 1 to 5 | always |
| rationale | one or two free-text sentences | always |

## 2. The 19 frames

### Sovereignty and nation

**F01 Great Replacement / Demographic Threat.** Native European populations are being deliberately replaced through migration, low birth rates, and elite policy. Keywords: Replacement, Umvolkung, remigration, Volkstod, Grand Remplacement, "we will be replaced." Distinct from F02: F01 invokes deliberateness; F02 is pure volume or burden.

**F02 Migration as Burden / Crisis.** Migration overwhelms public services, housing, welfare, schools. Resource and capacity framing. Keywords: housing crisis, welfare drain, schools overwhelmed, "costs the taxpayer," specific migration numbers.

**F03 Migration as Crime / Security Threat.** Migration causes crime and insecurity. Specific incidents (attacks, assaults, terror) used to indict policy, or structural claims (no-go zones, crime statistics, jihadism). Keywords: "no-go zones," knife crime, sexual violence, terror, deportation, named victims or attackers, MENA, jihadist, riot.

**F04 Islam as Civilizational Threat.** Islam is incompatible with European civilization; Islamization is happening; Christian and Western civilization is threatened by Islam specifically. Keywords: Islamization, sharia, Christian Europe, Judeo-Christian, mosque construction, halal, hijab or burqa bans, Reconquista. Distinct from F03: F03 is crime, F04 is civilizational. Distinct from F19: F04 is Islam-in-Europe, F19 is the Middle East war.

**F05 National Sovereignty vs. Supranational Body.** The EU (or ECHR, UN, ECJ) is overriding national democracy. Keywords: sovereignty, Brussels, dictat, unelected, "take back control," nation, fatherland, Wille des Volkes.

**F06 Patriotism / National Pride.** Celebration of nation, flag, history, heroes, traditions. Often paired with rejection of those who do not share this pride. Keywords: patriot, fatherland, "proud to be," flag, heritage, ancestors.

### Elite and system

**F07 Anti-Elite / Anti-Establishment Populism.** A corrupt elite (political, financial, media) works against the people. The people versus the establishment is the master cleavage. Keywords: elite, establishment, system, "the people," globalists, Soros, Schwab, "out of touch," "sie da oben," "ils." Code F07 as primary only when anti-elite is the main argument; if the tweet is primarily about a substantive policy frame with anti-elite delivery style, code the substantive frame as primary and F07 as secondary.

**F08 Anti-Mainstream Media (structural).** Established media is structurally biased, lying, propagandistic, suppressing truth. Programmatic critique of "the media" as institution. Keywords: Lügenpresse, Systemmedien, "fake news media," MSM, propaganda, censorship, Staatsfunk. Tactical defensive replies to one specific journalist are not F08 (test: would the claim still hold if a different journalist had done the same thing?).

**F09 Anti-NGO / Soros / Foundation Conspiracy.** Civil society organizations, NGOs, foundations (especially Open Society) are tools of elite manipulation, funded to engineer migration, gender ideology, or regime change. Keywords: Soros, Open Society, NGO sea rescue, "funded by," astroturf, Seenotrettung as smuggling.

### Ideology and culture

**F10 Anti-Gender / Anti-Woke / Anti-LGBTQ.** Gender ideology, wokeness, LGBTQ activism is imposed on children and society and threatens the natural family, traditional values, biological sex. Keywords: gender ideology, woke, drag, transgender (often in scare quotes), "protect the children," natural family, biological sex, Frühsexualisierung, Genderwahn.

**F11 Climate Policy as Economic Warfare.** Green and climate policies attack ordinary people (farmers, drivers, workers) to enrich elites or impose control. Keywords: Klimasekte, "green madness," Green Deal, EVs, gas boilers, farmers' protests, Heizungshammer, "ecology punishes the poor."

**F12 Family Values / Traditional Society.** Traditional family, marriage, motherhood, religion under attack. Less aggressive antagonists than F10. Keywords: family, marriage, motherhood, fatherhood, faith, Christianity, traditions, pro-life, abortion (negatively).

**F13 Free Speech / Censorship / Cancel Culture.** Speech is suppressed; political enemies silenced, deplatformed, prosecuted for opinion. Keywords: censorship, deplatformed, free speech, Meinungsfreiheit, cancel culture, "Hausdurchsuchung wegen Meme."

### Geopolitics

**F14 Ukraine War / NATO Skepticism.** Position on the Ukraine war ranging from "should not escalate" to "is not worth our money" to "this is a US or NATO proxy war." Frames support for Ukraine as elite-driven. Keywords: proxy war, "no more weapons," Zelensky (typically critical), "American war," diplomacy. Note: heterogeneous within the right (Polish PiS is pro-Ukraine, AfD skeptical, Italian Lega ambivalent). Code by stance.

**F15 Foreign Far-Right Ally Solidarity.** Trump, Bukele, Milei, Orbán as international icon, Wilders citing partners, framed as ally, model, or validator. Domestic struggles framed as part of the same global movement. Keywords: Trump, MAGA, "drain the swamp," Bukele, Milei, "we're the same fight," "patriots international." Diplomatic courtesy alone (formal congratulations without ideological alignment) is null.

**F16 Russia / China Geopolitics.** Russia (sometimes China) framed as civilizational ally against the woke West, or as a legitimate sovereign actor unfairly demonized. Keywords: "Russophobia," BRICS, "multipolar world."

**F19 Iran / Israel / Middle East War.** Position on the Israel-Iran-US conflict (June 2025 onward) and adjacent Middle East confrontations. Three sub-stances: pro-Israel and anti-Iran (Israel defends Western civilization, Iran as terrorist state); anti-war and anti-interventionist (the war is a US, Israel, or neocon project Europe should not pay for); anti-immigration spillover (the war means Middle Eastern refugees pose a threat to Europe, in which case primary is often F03 or F04 with F19 as secondary). Keywords: Iran, Israel, Netanyahu, IDF, IRGC, Tehran, Hamas, Hezbollah, Houthis, "Iranian regime," "neocon war," "no more endless wars."

### Mobilization

**F17 Election / Movement Mobilization.** Direct call to vote, attend a rally, donate, share. Election framed as existential moment. Movement-building. Keywords: "vote for us," rally announcement, "join us," polling numbers, candidate announcements, hashtag campaigns. Code F17 as primary only when mobilization is the dominant content; otherwise secondary.

**F18 Victory / Defiance / Strength.** The movement is winning, growing, unstoppable. Mockery of weakened opponents. Keywords: "we are growing," polling jump, "they tried to stop us," "victory," election results, "the wave is coming."

## 3. The issue field

Pick exactly one. A coarser cross-cut than primary_frame.

| Value | Use for |
|---|---|
| immigration | Migrants, asylum, borders, integration (F01, F02, F03 typically) |
| culture_war | Gender, woke, family, religion, education curriculum (F04, F10, F12) |
| eu_sovereignty | EU, Brussels, supranational courts (F05) |
| economy | Taxes, jobs, inflation, industry, energy prices |
| climate_green | Climate policy, Green Deal, farmers' protests (F11) |
| ukraine_geopolitics | Ukraine, Russia, NATO, Eastern Europe foreign policy (F14, F16) |
| middle_east_war | Iran or Israel or US conflict, Gaza, Hamas, Hezbollah (F19) |
| foreign_allies | Trump, Bukele, Milei, Orbán in solidarity context (F15) |
| media_speech | Media bias, censorship, free speech (F08, F13) |
| crime_security | Crime that is not migration-anchored (rare) |
| election_mobilization | Active campaigning, rally calls, vote-for-X (F17) |
| governance | Routine politics (laws, parliamentary procedure, court rulings) without strong frame |
| conspiracy | Deep-state, Epstein, "elite blackmail networks," secret-knowledge framings |
| personal_logistical | "I'll be on TV," personal tributes, diplomatic courtesy, off-topic |
| other | Does not fit above. Describe in rationale. |

## 4. The antagonist fields

primary_antagonist is a single value, the dominant antagonist constructed in the tweet. Use `none` when the tweet constructs no antagonist. secondary_antagonists is a list of 0 to 3 additional antagonists. Both fields use the same controlled vocabulary.

| Value | Use for |
|---|---|
| eu_brussels | European Commission, EU as institution, "Brussels," EU Parliament |
| national_government | Current government in the politician's own country |
| the_left | Generic left, socialists, "ultra-left," "Sozialisten" |
| establishment_right | Mainstream conservative parties seen as collaborators (CDU/Merz, Tories pre-Reform) |
| migrants | Migrants as group |
| islam | Islam, Muslims as cultural or civilizational antagonist |
| iran_islamists | Iran, IRGC, Hezbollah, Hamas, Houthis as geopolitical antagonist |
| media | MSM, public broadcasters, specific named outlets |
| globalists | "Globalists," WEF, Davos, Soros (conspiratorially), "deep state" |
| soros_ngos | Specifically Soros, Open Society, or NGO funding networks |
| the_woke | "Woke," gender activists, LGBTQ activists |
| climate_movement | Greta, climate activists, Klimasekte |
| judges_courts | ECHR, ECJ, constitutional courts |
| russia | Russia as antagonist (rare; e.g., Polish PiS) |
| ukraine_zelensky | Zelensky, Ukraine as antagonist |
| the_war_party | "Neocons," US or NATO or Israel framed as warmongers |
| foreign_interests | Generic "foreign powers" hostile to the nation |
| none | No antagonist constructed |
| other | Does not fit above. Describe in rationale. |

## 5. The valence field

Required only when primary_frame is non-null. Pick the dominant if mixed.

| Value | Use for |
|---|---|
| threat | Frames the world as dangerous, declining, under attack |
| mockery | Ridicules opponents, cites their failures |
| victory | Celebrates wins, vindication, growth |
| mobilization | Calls audience to action (vote, attend, share, donate) |
| defensive | Defends the politician or movement against attack |
| solidarity | Aligns with allies (foreign or domestic), expresses unity |

## 6. When primary_frame is null

Roughly 31% of panel tweets carry no far-right frame. Code null for:

- Diplomatic and courtesy content (congratulations, condolences, generic greetings).
- Broadcast logistics ("I'll be on @CNEWS at 8am," "LIVE: debate stream").
- Parliamentary or legislative procedure with no frame.
- Personal tributes to colleagues.
- Casual conversation with no political content.
- Off-topic content (sport, food, family, architecture) when not used as a culture-war hook.
- Pure factual reporting with no frame embedded.
- Insufficient text (cryptic replies, single emojis, hashtag-only tweets) per Rule 9.
- Tactical defensive replies to one specific journalist without structural claim, per Rule 7.

When null, still code issue, primary_antagonist, secondary_antagonists, and confidence. Leave valence blank.

## 7. Coding rules

1. **Code what is in the tweet.** Do not import the politician's general profile. If Weidel posts about taxes without F01 or F07 framing, code accordingly.

2. **Media accounts encode frames through topic selection.** AUF1TV, Junge Freiheit, geenstijl, samhallsnytt, COMPACT post "news" headlines. Treat the framing implicit in the headline (vocabulary, scare quotes, what is emphasized) as the account's argument.

3. **Reply and quote targets are context, not the unit of coding.** The unit is the politician's own text. The quoted or replied-to content is shown for context, to disambiguate what the politician's tweet is responding to. If the politician's text is empty or a single emoji and the substance is entirely in the quoted tweet, default to null per Rule 9.

4. **Two equally strong frames: prefer the earlier code.** Tied between F01 and F07? Pick F01, put F07 in secondary.

5. **Cross-language coding.** Code in the original language whenever possible. Use machine translation as fallback, with confidence capped at 3.

6. **Do not invent frame codes.** If a tweet seems to need a frame not in this codebook, use null with a detailed rationale.

7. **F08 vs F07-defensive.** A tweet attacking media is F08 only if the claim is structural (about media as institution). Tactical defensive replies to one specific journalist are not F08. Test: would the claim still apply to a different journalist doing the same thing?

8. **F19 priority over F04 and F14 when geopolitical.** When a tweet is centrally about the Israel, Iran, or US war, code F19 as primary even if Islam-vocabulary or anti-war or anti-NATO vocabulary appears. F04 is for Islam in Europe; F14 is for Ukraine; F19 is the Middle East frame.

9. **Short tweets default to null.** Tweets with fewer than about 50 characters of substantive text (after stripping URLs and mentions) default to primary_frame = null, confidence = 4, rationale = "insufficient text." Exception: if a short tweet contains an unambiguous frame keyword (e.g., "Remigration jetzt!" goes to F01), code the frame but cap confidence at 3.

10. **Replies to other panel members.** Code the politician's words; treat the parent tweet as context. Do not assume the replier shares the parent's frame. Many in-network replies are corrections, jokes, or topic shifts.

## 8. Worked examples

"AfD wins big in Saxony!"
primary_frame: F18, valence: victory, issue: election_mobilization.

"Brussels is forcing us to accept more migrants"
primary_frame: F05, secondary_frames: [F02], primary_antagonist: eu_brussels, secondary_antagonists: [migrants].

"The lying media won't tell you about the gang rape in Munich"
primary_frame: F03, secondary_frames: [F08], primary_antagonist: migrants, secondary_antagonists: [media].

"@ArminWolf so we're far-right now? Good to know."
primary_frame: null or F07-defensive. Not F08 (tactical, not structural). primary_antagonist: media, confidence: 3 or 4.

"Israel has every right to defend itself against the Iranian regime."
primary_frame: F19 (pro-Israel), primary_antagonist: iran_islamists, valence: solidarity.

"Trump won! The world is changing!"
primary_frame: F15, secondary_frames: [F18], valence: solidarity.

"Auguri al Presidente Milei"
primary_frame: null. Diplomatic courtesy. F15 requires alignment, not just greeting.

"Higher taxes will destroy German industry"
primary_frame: null unless paired with anti-elite framing. issue: economy.

## 9. Validation by frame

Hand-coded sample size and validation strength, carried forward from v3.

| Frame | n in 250-round | Strength |
|---|---|---|
| F07 | 40 | Strong |
| F17 | 19 | Strong |
| F18 | 16 | Strong |
| F05, F15 | 13 each | Strong |
| F03 | 12 | Strong |
| F11 | 11 | Strong |
| F02 | 9 | Moderate |
| F04 | 8 | Moderate |
| F13 | 7 | Moderate |
| F08 | 6 | Moderate |
| F14 | 5 | Moderate |
| F10 | 4 | Weak |
| F12 | 3 | Weak |
| F01, F09 | 2 each | Weak |
| F06, F16 | 1 each | Weak |
| F19 | 0 to 1 | Untested in hand-coded round |

Frames with weak validation are reported as exploratory categories in the methods chapter, per Riff et al. (2019).
