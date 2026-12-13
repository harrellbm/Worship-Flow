// >>> USER GUIDE BEGIN
// ============================================================================
// worshipPlanning_v2.typ  -  USER GUIDE
//============================================================================
//
// CONTENTS
//   1. What this library is
//   2. Quick start
//   3. Writing a scripture block (the format reading / gospel / callResp expect)
//   4. Function reference
//        4.1  Spacing ........ endSpace, narrowSpace, standSpace
//        4.2  addOrdEnding .... 1st, 2nd, 3rd ...
//        4.3  LitLine ......... a three-column order-of-service line
//        4.4  PnC ............. speaker lines (Pastor / People / Reader ...)
//        4.5  instL, instC .... italic instructions
//        4.6  versionNames .... which version lines are recognised
//        4.7  reading ......... Old Testament, Epistle, Psalm readings
//        4.8  gospel .......... the Gospel reading
//        4.9  callResp ........ responsive (alternating) readings
//        4.10 scripture ....... lectionary list for planning sheets
//        4.11 music ........... hymn list
//        4.12 sermon .......... sermon summary
//        4.13 setting ......... coloured banner for a service
//        4.14 end ............. end-of-block ornament and column break
//   5. Recipes (complete documents)
//   6. Troubleshooting
//   7. Internal helpers (do not call these)
//   8. Using the bible_to_typst.py generator
//
// ----------------------------------------------------------------------------
// 1. WHAT THIS LIBRARY IS
// ----------------------------------------------------------------------------
// Two kinds of things live here.
//
//   Congregation-facing pieces, for the printed service folder:
//       reading, gospel, callResp, PnC, LitLine, instL, instC
//
//   Planning-sheet pieces, for the pastor's own planning pages:
//       setting, scripture, music, sermon, end
//
// Everything is an ordinary Typst function. Nothing here changes your page
// size, fonts or margins; you set those yourself (see Quick start).
//
// Requires Typst 0.11 or newer.
//
// ----------------------------------------------------------------------------
// 2. QUICK START
// ----------------------------------------------------------------------------
// Option A - keep the library next to your document and import it:
//
//     #import "worshipPlanning_v2.typ": *
//
//   Put worshipPlanning_v2.typ in the same folder as your .typ file (in the
//   Typst web app: the same project). The  : *  imports every public name.
//
// Option B - a flat, single-file document: paste the whole library (minus this
// guide, if you like) at the top of your document instead of the #import line.
// bible_to_typst.py (section 8) produces files in this form.
//
// Then set up the page and font. This is the setup used for the service folder
// (US Letter, 19 pt Linux Libertine, cross-ornament page numbers, "✠ 1 of 5 ✠"):
//
//     #set page(
//       paper: "us-letter",
//       numbering: (..nums) =>
//         text(size: 11pt, baseline: -1.5pt, "\u{2720}  ")
//         + nums.pos().map(str).join(" of ")
//         + text(size: 11pt, baseline: -1.5pt, "  \u{2720}"),
//     )
//     #set text(font: "Linux Libertine", lang: "en", size: 19pt)
//
// A complete minimal document:
//
//     #import "worshipPlanning_v2.typ": *
//     #set page(paper: "us-letter")
//     #set text(font: "Linux Libertine", lang: "en", size: 19pt)
//
//     #reading(type: "Epistle", leader: "r", people: "pe")[
//     1 Thessalonians 5:16-24
//
//     English Standard Version
//     Rejoice always, pray without ceasing, give thanks in all circumstances.
//     ]
//
// That prints a header line (EPISTLE READING ... 1 Thessalonians 5:16-24), the
// reader's announcement, the text, and the "This is the Word of the Lord" /
// "Thanks be to God" response, then starts a new page.
//
// ----------------------------------------------------------------------------
// 3. WRITING A SCRIPTURE BLOCK
// ----------------------------------------------------------------------------
// reading, gospel and callResp all take the passage as the content block in
// square brackets. The block has up to three parts, in this order:
//
//     [
//     Matthew 3:2-6                  <- 1. the reference
//                                    <-    a blank line (an empty line, or one
//                                          holding only a space)
//     English Standard Version       <- 2. the version line (optional)
//     "Repent, for the kingdom ..."  <- 3. the text
//     ]
//
//   * The REFERENCE is whatever comes before the version line (or, if there is
//     no version line, before the first blank line). The book and chapter are
//     read from it to build the spoken announcement ("... the 3rd chapter of
//     ..."). Any normal reference works: "Psalm 23", "Matthew 3:2-4:11",
//     "Luke 1:46b-55", "1 Thessalonians 5:16-24", "Isaiah 61:1-4, 8-11".
//   * The VERSION LINE is dropped from the output. It is recognised by its
//     exact text; see versionNames (4.6). If your block has no version line,
//     leave it out.
//   * The TEXT is printed exactly as you wrote it. A blank line starts a new
//     paragraph. A single line break inside a paragraph is just a space; to force
//     a line break (poetry) end the line with a backslash:
//
//         The Lord is my shepherd; \
//         I shall not want.
//
//   * Instead of writing the reference as the first line you can pass it as an
//     argument: #reading(ref: "Mark 1:1-8")[ ...text only... ]
//
// Typing text into Typst markup - things to watch for:
//   * A straight quote mark (' or ") is turned into the right curly quote by
//     Typst automatically. Curly quotes pasted in are kept as they are.
//   * These characters mean something to Typst and must be written with a
//     backslash if they appear in scripture text:   \#  \$  \*  \_  \@  \<  \>
//     \[  \]  \~  \`   (and \\ for a backslash itself).
//   * A line that BEGINS with -  +  /  =  or a number and a dot ("1.") starts
//     a list or heading in Typst; put a backslash first (\- , \= , 1\. ).
//   * Two hyphens in a row become an en dash. Paste real dashes (-- or the
//     em dash) as you want them.
//
// ----------------------------------------------------------------------------
// 4. FUNCTION REFERENCE
// ----------------------------------------------------------------------------
// Notation: name(arg: default, ...) - arguments are optional unless marked
// REQUIRED. "[ ... ]" means a content block; "body" is that block.
//
// == 4.1 Spacing: endSpace, narrowSpace, standSpace ===========================
//
//     endSpace      0.7em    the normal gap after a block
//     narrowSpace   -0.6em   a negative gap that pulls the next block closer
//
//     standSpace(space: true)
//
//   Adds vertical space. Used internally by LitLine and callResp, and available
//   to you directly.
//       space: true   add endSpace (0.7em)
//       space: false  add nothing (leave Typst's normal spacing)
//       space: none   add narrowSpace (tighten)
//
//   Example:
//       #standSpace()              // normal gap
//       #standSpace(space: none)   // pull up
//
// == 4.2 addOrdEnding =========================================================
//
//     addOrdEnding(chapter: " ")
//
//   Returns a number with a superscript ordinal ending: 1st 2nd 3rd 4th ...
//   11th 12th 13th 21st 22nd 111th 112th 113th. Takes a number or a string.
//   Text that holds no digits is returned unchanged.
//
//   Example:
//       The #addOrdEnding(chapter: 23) Psalm     // prints: The 23rd Psalm
//       #addOrdEnding(chapter: "111")            // prints: 111th
//
// == 4.3 LitLine ==============================================================
//
//     LitLine(title: "", name: "", ref: "", space: true)
//
//   One line of the order of service in three columns: the TITLE at the left
//   (bold capitals), the NAME in the middle (italic), the REF at the right
//   (bold italic). Typical use: hymns and canticles.
//       title  the heading, printed in capitals          "Hymn of Praise"
//       name   the name of the piece                      "Gloria in Excelsis"
//       ref    where to find it (hymnal number etc.)      "LSB 154"
//       space  gap afterwards, as for standSpace          true / false / none
//
//   Example:
//       #LitLine(title: "Hymn of Praise", name: "Gloria in Excelsis", ref: "LSB 154")
//       #LitLine(title: "Kyrie")                         // name and ref may be empty
//
// == 4.4 PnC (speaker notation) ===============================================
//
//     PnC(PorC, body)     both REQUIRED:  PnC("code")[text]
//
//   One spoken line with a label in front. Wrapped lines hang under the start
//   of the text, whatever the label's width.
//
//       code  label printed        meaning                          weight
//       ----  -------------------  -------------------------------  -------
//       p     ℙ:                   pastor (short)                   regular
//       pa    ℙastor:              pastor (spelled out)             regular
//       l     𝕃:                   leader (short)                   regular
//       le    𝕃eader:              leader (spelled out)             regular
//       r     ℝeader:              reader (spelled out)             regular
//       c     ℭ:                   congregation (short)             BOLD
//       pe    Ρeople:              people (spelled out)             BOLD
//       a     Αll:                 all together                     BOLD
//       rs    ℜesponse:            a general response               BOLD
//       e     Εlder:               elder (spelled out)              regular
//
//   (The first letters are letterlike symbols: double-struck P, L and R,
//   black-letter C and R; the E of Elder is a Greek capital, see below.)
//
//   Rule of thumb: regular weight = the leader's lines, bold = the
//   congregation's lines. Regular lines sit tight against the line after them
//   (so the call and its response read as a pair); bold lines do not. The one
//   exception is e (elder): it is regular weight but is not tucked up, as in
//   the original library. To change that, edit its entry in the _pnc table
//   and set  tight: true.
//
//   An unknown code stops the build with a message listing the valid codes.
//
//   The first letters of "People", "All" and "Elder" are the Greek capitals
//   Rho, Alpha and Epsilon. They look identical to P, A and E, but a text
//   search for "People" in the finished PDF will not find them.
//
//   Example (a call and response):
//       #PnC("p")[The Lord be with you.]
//       #PnC("c")[And also with you.]
//
//       #PnC("le")[Let us pray.]
//       #PnC("a")[Amen.]
//
// == 4.5 instL, instC =========================================================
//
//     instL(body)     instruction at the left margin, small italic
//     instC(body)     instruction centred, small italic
//
//   For rubrics such as "Stand" or "(All make the sign of the cross)".
//   instL tucks the next line up under it.
//
//   Example:
//       #instL[Stand]
//       #PnC("p")[In the name of the Father and of the Son and of the Holy Spirit.]
//       #instC[(All make the sign of the cross)]
//
// == 4.6 versionNames =========================================================
//
//     versionNames    an array of translation names
//
//   Any line whose entire text is one of these is treated as the version line
//   and removed from the output. Built in: English Standard Version, New
//   International Version, King James Version, New King James Version, New
//   American Standard Bible, Christian Standard Bible, Revised Standard
//   Version, New Revised Standard Version, Legacy Standard Bible, Evangelical
//   Heritage Version, Berean Standard Bible, New Living Translation.
//
//   To use another translation, add its exact name to the list in this file
//   (search for "let versionNames"). Without that the line would print as if
//   it were scripture text.
//
// == 4.7 reading ==============================================================
//
//     reading(body,
//             type: "General", intro: true, resp: true,
//             leader: "l", people: "c", pageBk: true, ref: none)
//
//   A reading that is NOT a Gospel: Old Testament, Epistle, Psalm, or any
//   other. body is the block described in section 3 (REQUIRED, written in
//   square brackets after the arguments).
//
//       type    The kind of reading, as printed. It makes the header
//               ("Old Testament" -> OLD TESTAMENT READING) and the
//               announcement. Use "Old Testament", "Epistle" or "Psalm" for
//               the usual services. "Psalm" is special: see below.
//       intro   true  print the header line and announcement, then the text
//               false print only the text (put no reference line in the block)
//       resp    true  end with "This is the Word of the Lord." / "Thanks be
//                     to God."
//               false no closing response (normal for a Psalm)
//       leader  PnC code for the announcer's lines.  l (default), r, le, p, pa
//       people  PnC code for the congregation's lines. c (default), pe, a
//       pageBk  true  start a new page afterwards (default)
//               false carry on on the same page. The page break is "weak":
//               the last reading in a document adds no blank page.
//       ref     give the reference here instead of as the first line of body.
//
//   What is printed (intro: true):
//       OLD TESTAMENT READING                         Isaiah 61:1-4, 8-11
//       Reader: The Old Testament reading comes from the 61st chapter of Isaiah.
//       ...the text...
//       Reader: This is the Word of the Lord.
//       People: Thanks be to God.
//
//   With type: "Psalm" the announcement reads "The Psalm reading comes from
//   the 23rd Psalm." (there are no "chapters" of a Psalm).
//
//   Conventions used in the service folder:
//       Old Testament / Epistle:  leader: "r", people: "pe"
//       Psalm:                    leader: "r", people: "pe", resp: false
//
//   Examples:
//       #reading(type: "Old Testament", leader: "r", people: "pe")[
//       Isaiah 61:1-4, 8-11
//
//       English Standard Version
//       The Spirit of the Lord God is upon me, ...
//       ]
//
//       #reading(type: "Psalm", resp: false, leader: "r", people: "pe",
//                ref: "Psalm 126")[
//       When the Lord restored the fortunes of Zion, we were like those who dream.
//       ]
//
//       // text only, no header or announcement, and stay on the page:
//       #reading(intro: false, resp: false, pageBk: false)[
//       Some words to read in the middle of a page.
//       ]
//
//   A reading with an empty block prints only its header (a placeholder you
//   can fill in later).
//
// == 4.8 gospel ===============================================================
//
//     gospel(body,
//            type: "Gospel", intro: true, leader: "p", people: "c",
//            resp: true, pageBk: true, ref: none)
//
//   The Gospel reading. Same block format and the same arguments as reading,
//   with different defaults and different wording.
//
//   What is printed (intro: true):
//       HOLY GOSPEL READING                                   Matthew 3:2-6
//       Pastor: The Holy Gospel according to St. Matthew the 3rd chapter.
//       People: Glory to You, O Lord.
//       ...the text...
//       Pastor: This is the Gospel of the Lord.
//       People: Praise to You, O Christ.
//
//   The type text is spliced into "The <type> according to St. <book> ...", so
//   pass type: "Holy Gospel" to get the wording above (the default "Gospel"
//   gives "The Gospel according to St. Matthew ...").
//
//   Convention used in the service folder:
//       #gospel(type: "Holy Gospel", leader: "pa", people: "pe")[
//       John 1:6-8, 19-28
//
//       English Standard Version
//       There was a man sent from God, whose name was John. ...
//       ]
//
//   A PSALM IN THE GOSPEL SLOT. Use  type: "Psalm"  and the header becomes
//   GOSPEL READING with the announcement "The Gospel according to the 118th
//   Psalm." (followed by the usual "Glory to You, O Lord." and Gospel
//   responses). The Psalm wording is also used whenever the reference is a
//   Psalm, whatever type you give, so you never get "St. Psalm".
//
//       #gospel(type: "Psalm", leader: "pa", people: "pe")[
//       Psalm 118:19-29
//
//       English Standard Version
//       Open to me the gates of righteousness, that I may enter through them.
//       ]
//
//   If the reference has no chapter number the announcement falls back to
//   "The Holy Gospel according to St. <whatever you wrote>."
//
// == 4.9 callResp =============================================================
//
//     callResp(body,
//              form: "Responsive Psalm", leader: "p", people: "c", space: true)
//
//   A responsive reading: the text is split into lines and the lines are
//   spoken alternately by the leader and the people. body comes LAST: either in
//   square brackets after the arguments, or as a string / raw block inside the
//   parentheses.
//
//       form    "Responsive Psalm" (default)  prints a header and reads the
//               reference (and version line) from the top of the body.
//               Any other text, e.g. "Responsive Reading"  prints no header;
//               every line of the body is a speaking line.
//       leader  PnC code for odd lines (1st, 3rd, ...).   p (default)
//       people  PnC code for even lines (2nd, 4th, ...).  c (default)
//       space   gap afterwards, as for standSpace.         true / false / none
//
//   A blank line between verses puts a gap in the printout. The alternation
//   does NOT restart after a gap.
//
//   HOW LINES ARE FOUND - this matters. Typst does not remember where you
//   pressed Enter, so there are three ways to give the text:
//
//     1. A raw block (triple backticks)  - EXACT. Every line is one line.
//     2. A string "line one\nline two"   - EXACT.
//     3. A content block [ ... ]         - BEST EFFORT. Line breaks are guessed
//        from the gaps between pieces of text. A line that ends with a colon,
//        or one that starts with a quotation mark, dash or bracket, can be
//        merged with its neighbour. Quick for simple psalms; for anything with
//        tricky punctuation use 1 or 2.
//
//   Quotation marks: a content block gets Typst's automatic curly quotes, but
//   a string or raw block is printed literally, so a straight ' or " stays
//   straight. In those two forms type the curly marks yourself (’ “ ”).
//
//   Examples:
//       // exact, with header taken from the first line
//       #callResp(leader: "l", people: "c", ```
//       Psalm 23:1-3
//
//       King James Version
//       The Lord is my shepherd; I shall not want.
//       He maketh me to lie down in green pastures:
//       he leadeth me beside the still waters.
//       He restoreth my soul:
//       he leadeth me in the paths of righteousness for his name's sake.
//       ```)
//
//       // no header, content block
//       #callResp(form: "Responsive Reading")[
//       We praise you, O God;
//       we acclaim you as Lord.
//       ]
//
// == 4.10 scripture ===========================================================
//
//     scripture(body, display: true)
//
//   Formats a list of the week's readings, copied from a lectionary export
//   (Logos), for a planning sheet. This function was carried over unchanged
//   from the original library and works by looking at each piece of text in
//   the block and applying these rules in order:
//
//     1. The words  Advent, Christmas, Epiphany, Lent, Easter, Pentecost,
//        Trinity  (alone) become a heading.
//     2. A piece containing digits, a hyphen and then letters (like "12-Dec")
//        gets a small gap above and two spaces after.
//     3. A piece naming a day (Sunday, Wednesday, Thursday, Friday, Christmas,
//        Epiphany, Pentecost, Transfiguration, Thanksgiving, Saints,
//        Reformation) is printed bold, followed by a line break and an indent.
//        If it contains "Christmas Day", "Midnight", "Saints" or "Reformation"
//        it also gets an extra break and a deeper indent first.
//     4. Any other piece containing a word followed by a space gets two
//        spaces in front.
//     5. Everything else is printed as it is.
//     The phrases "Open in Logos Bible Software" and "(if available)" are
//     removed first.
//       display  false hides it (see "Hiding planning sections" in the recipes)
//
//   Because the rules depend on how the pasted text is broken into pieces by
//   Typst, check the result against your own export and adjust the rules in
//   this file if needed.
//
//   Example:
//       #scripture[
//       Advent
//       Advent 3 Sunday
//       Isaiah 61:1-4, 8-11
//       1 Thessalonians 5:16-24
//       John 1:6-8, 19-28
//       ]
//
// == 4.11 music ===============================================================
//
//     music(notes: "", opening: "Title of Song", praise: "Title of Song",
//           sermon: "Title of Song", dist: "Title of Song",
//           closing: "Title of Song", display: true)
//
//   A "Music" heading, one italic-labelled line per hymn, and a rule beneath.
//       opening  Opening Hymn          praise   Hymn of Praise
//       sermon   Sermon Hymn           dist     Distribution Hymns
//       closing  Closing Hymn
//       notes    a free line of text above the hymns (omitted when empty)
//       display  false hides the whole block
//
//   Example:
//       #music(opening: "O Come, O Come, Emmanuel", praise: "Gloria Patri",
//              sermon: "On Jordan's Bank", dist: "Hark the Glad Sound",
//              closing: "Savior of the Nations, Come")
//
//   The heading is a real Typst level-2 heading, so it will appear in any
//   #outline() and follows your heading styles.
//
// == 4.12 sermon ==============================================================
//
//     sermon(text: "The Bible", focus: "God's good work toward us.",
//            function: "What the hearers should do, say or take away.",
//            goal: "My purpose in this sermon.",
//            malady: "The sin being addressed.",
//            means: "How all of this should happen.",
//            notes: "", display: true)
//
//   A "Sermon" heading followed by labelled lines.
//       text      the sermon text, e.g. "Matthew 3:2-6"     } always printed
//       focus     God's good work toward us                  }
//       function  what the hearers should do, say or take away }
//       goal      the preacher's purpose     }
//       malady    the sin being addressed    } printed only if you change them
//       means     how it will happen         } from the placeholder wording
//       notes     free text under a "Notes" sub-heading (omitted when empty)
//       display   false hides the whole block
//
//   The three always-printed lines show placeholder text until you fill them.
//
//   Example:
//       #sermon(text: "Matthew 3:2-6",
//               focus: "God sends a forerunner to prepare the way.",
//               function: "Hearers repent and rejoice.",
//               goal: "Prepare hearts for the coming of the King.",
//               notes: "Keep the baptism application short.")
//
//   Notes: the argument is called text, so don't call Typst's text() function
//   inside this function's own block (you don't need to; it is only a name).
//   The "Notes" heading is tucked up beside the last line to save space; in a
//   narrow column it can touch that line. If it does, widen the column or
//   shorten the text above it.
//
// == 4.13 setting =============================================================
//
//     setting(date: "", color: "Green", setting: "Traditional",
//             communion: "TBD", notes: "", display: true)
//
//   A coloured banner that opens a service block, with a rule across the top
//   and small harpoon ornaments at the corners.
//       date       e.g. "Advent 3 - Dec 14, 2026" (omitted when empty)
//       color      liturgical colour: "Green", "Blue", "Purple", "White" (dark
//                  text), "Red" or "Black". Capitals don't matter. Anything
//                  else stops the build with a message.
//       setting    the order of service, e.g. "Divine Service 3", "Matins"
//       communion  e.g. "Communion", "No Communion", or "" to omit. Default TBD.
//       notes      a second line in the banner (candles, guests, etc.)
//       display    false hides the banner
//
//   The banner text reads  date - setting - communion  (parts that are empty
//   are left out).
//
//   Place it FIRST on a page or column, which is where it is designed to go.
//   It carries a built-in 4.7em upward pull that cancels the room its corner
//   ornaments would otherwise take; at the top of a page or column that pull
//   is ignored by Typst, mid-page it makes the banner sit snug under whatever
//   is above it. The rule and the corner ornaments reach about 5% beyond the
//   text area into the side margins, so keep side margins of 1.5 cm or more.
//
//   Example:
//       #setting(date: "Advent 3 - Dec 14, 2026", color: "Purple",
//                setting: "Divine Service 3", communion: "Communion",
//                notes: "Rose candle lit")
//
// == 4.14 end =================================================================
//
//     end(display: true)
//
//   Three small crosses, centred, followed by a column break. Close each
//   service block with it. In a two-column page the next block starts in the
//   next column; in a single-column page it starts on the next page.
//       display  false prints nothing and does not break
//
//   Example:
//       #end()
//
// ----------------------------------------------------------------------------
// 5. RECIPES
// ----------------------------------------------------------------------------
// A. A service folder (one reading per page)
//
//     #import "worshipPlanning_v2.typ": *
//     #set page(paper: "us-letter")
//     #set text(font: "Linux Libertine", lang: "en", size: 19pt)
//
//     #reading(type: "Old Testament", leader: "r", people: "pe")[
//     Isaiah 40:1-5
//
//     English Standard Version
//     Comfort, comfort my people, says your God.
//     ]
//
//     #reading(type: "Psalm", resp: false, leader: "r", people: "pe")[
//     Psalm 85:1-2, 8-13
//
//     English Standard Version
//     Lord, you were favorable to your land;
//     ]
//
//     #gospel(type: "Holy Gospel", leader: "pa", people: "pe")[
//     Mark 1:1-8
//
//     English Standard Version
//     The beginning of the gospel of Jesus Christ, the Son of God.
//     ]
//
// B. A two-column planning sheet (one service block per column)
//
//     #import "worshipPlanning_v2.typ": *
//     #set page(paper: "us-letter", columns: 2, margin: (x: 1.5cm, y: 2cm))
//     #set text(font: "Linux Libertine", lang: "en", size: 11pt)
//
//     #setting(date: "Advent 3", color: "Purple", setting: "Divine Service 3",
//              communion: "Communion")
//     #scripture[
//     Advent
//     Advent 3 Sunday
//     Isaiah 61:1-4, 8-11
//     ]
//     #music(opening: "O Come, O Come, Emmanuel", closing: "Savior of the Nations, Come")
//     #sermon(text: "Matthew 3:2-6", focus: "God sends a forerunner.",
//             function: "Hearers repent and rejoice.")
//     #end()
//
//     #setting(date: "Advent 3", color: "Green", setting: "Matins", communion: "")
//     #music(opening: "Come, Thou Long-Expected Jesus")
//     #end()
//
// C. Hiding planning sections (one source, two printouts)
//
//   Put one switch at the top and pass it to every planning block:
//
//     #let planning = false          // true: show planning sections
//
//     #setting(color: "Purple", display: planning)
//     #scripture(display: planning)[ ... ]
//     #music(display: planning)
//     #sermon(display: planning)
//     #end(display: planning)
//
//   With planning = false the document contains only the readings and
//   liturgy, with no banners, hymn lists or column breaks.
//
// D. Several things on one page
//
//   Add  pageBk: false  to a reading to stop it ending the page:
//
//     #reading(type: "Epistle", pageBk: false, leader: "r", people: "pe")[ ... ]
//     #gospel(type: "Holy Gospel", leader: "pa", people: "pe")[ ... ]
//
// E. A call and response by hand
//
//     #LitLine(title: "Invocation")
//     #instL[Stand]
//     #PnC("pa")[In the name of the Father and of the Son and of the Holy Spirit.]
//     #PnC("pe")[Amen.]
//
// ----------------------------------------------------------------------------
// 6. TROUBLESHOOTING
// ----------------------------------------------------------------------------
// "PnC: unknown notation ..."
//     A leader: or people: argument is not one of the codes in section 4.4.
//     The message lists the valid ones.
//
// "setting(): unknown color ..."
//     Use Green, Blue, Purple, White, Red or Black.
//
// The version line ("English Standard Version") shows up in the text.
//     The name is not in versionNames (4.6). Add it there, spelled exactly.
//
// The title is empty, or the first sentence of the text became the title.
//     The reference must be the first thing in the block and must be followed
//     by the version line or by a blank line. Or pass  ref: "Book 1:2-3".
//
// The announcement says "comes from The Book 5" or omits the chapter.
//     The reference has no "Book Number" pattern. Write it as "Jude 1:3-7",
//     not "Jude, verses 3-7".
//
// Text is missing, or Typst reports an error about unexpected characters.
//     A scripture character is being read as markup. See section 3 for the
//     list that needs a backslash.
//
// A responsive reading splits or merges lines in the wrong place.
//     Use a raw block or a string instead of [ ... ] (see 4.9).
//
// An extra blank page at the end.
//     This library no longer causes one. If you still see it, something else in
//     your document (e.g. a #pagebreak() after the last reading) is adding it.
//
// The speaker labels (the double-struck P, L, R and so on) show as empty boxes.
//     The font lacks those letterlike symbols. Linux Libertine has them.
//
// The banner from setting() runs into the page edge or sits tight under text.
//     Put it first on the page or column, and keep side margins of 1.5 cm or
//     more (its rule and corner ornaments extend 5% past the text area).
//
// ----------------------------------------------------------------------------
// 7. INTERNAL HELPERS (names beginning with an underscore - don't call these)
// ----------------------------------------------------------------------------
//     _pnc            the table of PnC codes and labels
//     _is-gap         is a piece of content a space or paragraph break?
//     _is-version     is a piece of content a version line?
//     _leaves         flattens a content block into a list of pieces
//     _str-join       joins strings
//     _plain          pieces -> plain text
//     _clean          collapses whitespace
//     _trim           removes blank pieces from both ends
//     _split-passage  splits a block into reference and text
//     _ref-parts      splits "1 John 3:16" into book / chapter / rest
//     _passage-header the two-part header line of a reading
//     _passage        the shared engine behind reading() and gospel()
//     _is-joiner, _group-lines, _items-from-str
//                     line detection for callResp()
// They may change between versions.
//
// ----------------------------------------------------------------------------
// 8. USING THE bible_to_typst.py GENERATOR
// ----------------------------------------------------------------------------
// bible_to_typst.py turns exported scripture text files (first line
// "2026-12-14 Matthew 3:2-6 (ESV)", then the text) into a finished .typ with
// this library pasted in and one reading / gospel block per file. The guide
// section of this file is left out of the generated document.
//
//     python bible_to_typst.py 2026-12-14_02_Matthew_3_2-6.txt
//     python bible_to_typst.py readings/ --compile
//
// Place this file (worshipPlanning_v2.typ) next to the script, or pass
// --lib PATH.
// <<< USER GUIDE END

// ============================================================================
// worshipPlanning_v2.typ  -  liturgical blocks for worship planning
//
// Drop-in replacement for worshipPlanning.typ. Every public name and every
// named argument of the original still works. Needs Typst 0.11+ (uses `context`).
//
// What changed:
//   * reading / gospel / callResp find the reference by STRUCTURE, not by token
//     position, so "Psalm 23", "Matthew 3:2-4:11", "Luke 1:46b-55" all work.
//   * reading and gospel share one implementation (they had drifted apart).
//   * addOrdEnding: 111th / 112th / 113th (was 111st / 112nd / 113rd).
//   * PnC: unknown codes raise an error; hanging indent measured per label;
//     "a" no longer pulls the next line up; every code sets style: "normal".
//   * Opening lines all end with a full stop.
//   * pageBk uses a weak page break, so the last reading adds no blank page.
//   * New optional argument  ref:  on reading / gospel (skips reference parsing).
//   * setting(): unknown colour names raise an error (was a silent no-fill).
//   * Merged from the "e" variant of the original: PnC code "e" (elder),
//     the pa / pe label spacing, and gospel(type: "Psalm") for a Psalm read in
//     the Gospel slot.
//   * scripture / music / sermon / end: logic unchanged.
// ============================================================================

// ---- spacing ---------------------------------------------------------------
#let endSpace = 0.7em
#let narrowSpace = -0.6em

// space: true adds a space, false leaves the usual amount, none narrows it.
#let standSpace(space: true) = {
  if space == true {
    v(endSpace)
  } else if space == none {
    v(narrowSpace)
  }
}

// ---- helpers: ordinals -------------------------------------------------------
// 1 -> 1st, 2 -> 2nd, 3 -> 3rd, 4 -> 4th, 11-13 -> th, 21 -> 21st, 111 -> 111th ...
#let addOrdEnding(chapter: " ") = {
  let m = str(chapter).match(regex("\\d+"))
  if m == none { return str(chapter) }
  let n = int(m.text)
  let suffix = if calc.rem(n, 100) in (11, 12, 13) {
    "th"
  } else {
    ("th", "st", "nd", "rd", "th", "th", "th", "th", "th", "th").at(calc.rem(n, 10))
  }
  str(n) + super(suffix)
}

// ---- LitLine ---------------------------------------------------------------
#let LitLine(title: "", name: "", ref: "", space: true) = {
  grid(columns: 3, gutter: 0.25fr,
    [#text(size: 1.1em, style: "normal", weight: "bold")[#upper[#title]]],
    [#text(size: 1em, style: "italic", weight: "regular")[#name]],
    [#text(size: 1em, style: "italic", weight: "bold")[#ref]]
  )
  standSpace(space: space)
}

// ---- speaker notation ------------------------------------------------------
/* Codes for PnC:
   p  simple pastor          c  simple congregation     l  simple leader
   pa spelled-out pastor     pe spelled-out people      le spelled-out leader
   r  spelled-out reader     a  spelled-out all         rs spelled-out response
   e  spelled-out elder
   Regular weight = leader lines (tucked up against the next line);
   bold = congregation lines.
   Optional per-code fields:  gap (space after the label, default 0.5em) and
   tight (tuck the next line up; default: true for regular, false for bold). */
#let _pnc = (
  p:  (bold: false, label: text(size: 1.3em, sym.PP + ":")),
  c:  (bold: true,  label: text(size: 1.2em, $\u{212D}$ + ":")),
  l:  (bold: false, label: text(size: 1.3em, sym.LL + ":")),
  pa: (bold: false, label: text(size: 1.3em, sym.PP) + "astor:"),
  pe: (bold: true,  gap: 0.4em, label: text(size: 1.3em, sym.Rho) + "eople:"),
  le: (bold: false, label: text(size: 1.3em, sym.LL) + "eader:"),
  r:  (bold: false, label: text(size: 1.3em, sym.RR) + "eader:"),
  a:  (bold: true,  label: text(size: 1.3em, sym.Alpha) + "ll:"),
  rs: (bold: true,  label: text(size: 1.6em, sym.Re) + "esponse:"),
  // elder: regular weight but, as in the original, not tucked up against the next line
  e:  (bold: false, tight: false, label: text(size: 1.4em, sym.Epsilon) + "lder:"),
)

#let PnC(PorC, body) = {
  assert(PorC in _pnc,
    message: "PnC: unknown notation \"" + str(PorC) + "\". Use one of: " + _pnc.keys().join(", "))
  let def = _pnc.at(PorC)
  let weight = if def.bold { "bold" } else { "regular" }
  let gap = def.at("gap", default: 0.5em)
  let lbl = text(weight: weight, def.label)
  // Wrapped lines hang under the start of the text, whatever the label's width.
  context {
    let hang = measure(lbl).width + gap
    par(hanging-indent: hang, {
      lbl
      h(gap)
      text(weight: weight, style: "normal", body)
    })
  }
  if def.at("tight", default: not def.bold) { v(-0.5em) }
}

// Instructions: small italic text set left
#let instL(body) = {
  text(size: 0.9em, style: "italic", weight: "regular")[#body]
  v(-0.5em)
}
// Instructions: small italic text set centred
#let instC(body) = {
  align(center,
    text(size: 0.9em, style: "italic", weight: "regular")[#body]
  )
}

// ---- reading machinery -----------------------------------------------------
// Bible text pasted into a content block arrives as a flat list of "leaves":
// text pieces, spaces and paragraph breaks. The functions below read that list
// by what each leaf IS, never by where it sits.

// A line consisting only of one of these is the version line and is dropped.
// Add your own translation names here if you use others.
#let versionNames = (
  "English Standard Version", "New International Version", "King James Version",
  "New King James Version", "New American Standard Bible", "Christian Standard Bible",
  "Revised Standard Version", "New Revised Standard Version", "Legacy Standard Bible",
  "Evangelical Heritage Version", "Berean Standard Bible", "New Living Translation",
)

// A leaf that is a space or paragraph break is a gap and is dropped from the start and end of a passage. A leaf that is not a string and is text() with a name in versionNames is the version line and is dropped from the start of a passage.
#let _is-gap(c) = c == [ ] or c == parbreak()
#let _is-version(c) = type(c) != str and c.func() == text and versionNames.contains(c.text.trim())

// content -> flat array of leaves (strings pass through as single leaves)
#let _leaves(c) = {
  if c == none {
    ()
  } else if type(c) == str {
    (c,)
  } else if c.has("children") {
    c.children.map(_leaves).flatten()
  } else {
    (c,)
  }
}

#let _str-join(parts) = parts.fold("", (a, b) => a + b)

// leaves -> plain string (spaces become " ", anything that is not text is ignored)
#let _plain(ls) = _str-join(ls.map(c => {
  if type(c) == str { c } else if c == [ ] { " " } else if c.func() == text { c.text } else { "" }
}))

#let _clean(s) = s.replace(regex("\\s+"), " ").trim()

// drop spaces / paragraph breaks from both ends
#let _trim(ls) = {
  let a = 0
  let b = ls.len()
  while a < b and _is-gap(ls.at(a)) { a += 1 }
  while b > a and _is-gap(ls.at(b - 1)) { b -= 1 }
  ls.slice(a, b)
}

// body -> (ref: "Matthew 3:2-6", rest: (leaves of the scripture text))
// Layout expected:   reference / blank line / version line / text
// The reference ends at the version line if there is one, else at the first
// paragraph break.
#let _split-passage(body) = {
  let ls = _leaves(body)
  let cut = ls.position(_is-version)
  if cut == none { cut = ls.position(c => c == parbreak()) }
  if cut == none {
    (ref: "", rest: _trim(ls))
  } else {
    (ref: _clean(_plain(ls.slice(0, cut))), rest: _trim(ls.slice(cut + 1)))
  }
}

// "1 Thessalonians 5:16-24" -> (book: "1 Thessalonians", chapter: "5", rest: ":16-24")
#let _ref-parts(ref) = {
  let m = ref.match(regex("^(.+?)\\s+(\\d+)(.*)$"))
  if m == none { none } else {
    (book: m.captures.at(0), chapter: m.captures.at(1), rest: m.captures.at(2))
  }
}

#let _passage-header(label, title) = grid(
  columns: (auto, 1fr), column-gutter: 0.5em, align: (left, right),
  text(size: 1.1em, style: "normal", weight: "bold")[#upper[#label Reading]],
  text(size: 1em, style: "italic", weight: "regular")[#title],
)

// One implementation behind reading() and gospel().
#let _passage(body, kind, ref, type, intro, leader, people, resp, pageBk) = {
  let parts = if ref != none {
    (ref: _clean(ref), rest: _trim(_leaves(body).filter(c => not _is-version(c))))
  } else if intro {
    _split-passage(body)
  } else {
    (ref: "", rest: _trim(_leaves(body).filter(c => not _is-version(c))))
  }

  if intro {
    _passage-header(type, parts.ref)
    if parts.ref != "" {
      let rp = _ref-parts(parts.ref)
      if kind == "gospel" {
        if rp == none {
          // Default case for Gospel readings
          PnC(leader)[The #type according to St. #parts.ref.]
        } else if lower(rp.book) in ("psalm", "psalms") {
          // a Psalm read in the Gospel slot: "The Gospel according to the 118th Psalm."
          PnC(leader)[The #type according to the #addOrdEnding(chapter: rp.chapter) Psalm.]
        } else {
          // a Gospel reading from a Gospel book: "The Gospel according to St. Matthew, the 3rd chapter."
          PnC(leader)[The #type according to St. #rp.book the #addOrdEnding(chapter: rp.chapter) chapter.]
        }
        PnC(people)[Glory to You, O Lord.]
      } else if kind == "psalm" {
        if rp == none {
          // Default case for Psalm readings
          PnC(leader)[The Psalm reading comes from #parts.ref.]
        } else {
          // a Psalm reading from a Psalm book: "The Psalm reading comes from the 118th Psalm."
          PnC(leader)[The Psalm reading comes from the #addOrdEnding(chapter: rp.chapter) Psalm.]
        }
      } else {
        if rp == none {
          // Default case for Old Testament / Epistle readings
          PnC(leader)[The #type reading comes from #parts.ref.]
        } else {
          // an Old Testament / Epistle reading from a Bible book: "The Epistle reading comes from the 3rd chapter of Jude."  
          PnC(leader)[The #type reading comes from the #addOrdEnding(chapter: rp.chapter) chapter of #rp.book.]
        }
      }
    }
    v(0.1em)
  }

  parts.rest.join()

  v(0.1em)
  if resp == true {
    if kind == "gospel" {
      // Gospel readings have a different response than the others.
      PnC(leader)[This is the Gospel of the Lord.]
      PnC(people)[Praise to You, O Christ.]
    } else {
      // Old Testament / Epistle / Psalm readings have the same response.
      PnC(leader)[This is the Word of the Lord.]
      PnC(people)[Thanks be to God.]
    }
  }
  if pageBk == true {
    pagebreak(weak: true)
  }
}

// Epistle / Old Testament / Psalm readings.
//   ref: give the reference explicitly instead of writing it as the first line.
#let reading(body, type: "General", intro: true, resp: true, leader: "l", people: "c", pageBk: true, ref: none) = {
  _passage(body, if type == "Psalm" { "psalm" } else { "reading" },
           ref, type, intro, leader, people, resp, pageBk)
}

// type: "Psalm" is for a Psalm read in the Gospel slot: the header says GOSPEL
// READING and the announcement is "The Gospel according to the 118th Psalm."
// (A Psalm reference is recognised even when type is something else.)
#let gospel(body, type: "Gospel", intro: true, leader: "p", people: "c", resp: true, pageBk: true, ref: none) = {
  _passage(body, "gospel", ref, if type == "Psalm" { "Gospel" } else { type },
           intro, leader, people, resp, pageBk)
}

// ---- responsive reading (alternating leader / people lines) -----------------
// The body may be
//   * a string or a raw block  -> every line of text is one line  (exact; preferred)
//   * a content block [ ... ]  -> best effort. Typst does not record where the
//     line breaks were, so a line break is guessed from the gaps between text
//     pieces. A line that ends in ":" or begins with a quote / dash / bracket may
//     be merged with its neighbour. Use a string or raw block when it matters.

// can this leaf never be the start/end of a line on its own?
#let _is-joiner(c) = type(c) == str or c.func() != text or (
  c.text.clusters().len() <= 1 and not c.text.contains(regex("[A-Za-z0-9]"))
)

// group leaves into lines, using gaps and paragraph breaks to separate them
#let _group-lines(ls) = {
  let out = ()
  let cur = none
  let prev = none
  let gap = false
  for c in ls {
    if c == parbreak() {
      if cur != none { out.push(cur) }
      out.push(parbreak())
      cur = none
      prev = none
      gap = false
    } else if c == [ ] {
      gap = true
    } else if cur == none {
      cur = c
      prev = c
      gap = false
    } else if gap and not (_is-joiner(prev) or _is-joiner(c)) {
      out.push(cur)
      cur = c
      prev = c
      gap = false
    } else {
      cur = cur + (if gap { [ ] } else { [] }) + c
      prev = c
      gap = false
    }
  }
  if cur != none { out.push(cur) }
  out
}

// Extract items from a string, optionally including a header
#let _items-from-str(s, header) = {
  let lines = s.replace("\r", "").split("\n").map(l => l.trim())
  let ref = ""
  while lines.len() > 0 and lines.first() == "" { lines = lines.slice(1) }
  if header and lines.len() > 0 {
    ref = _clean(lines.first())
    lines = lines.slice(1)
    while lines.len() > 0 and lines.first() == "" { lines = lines.slice(1) }
  }
  if lines.len() > 0 and versionNames.contains(lines.first()) { lines = lines.slice(1) }
  let items = ()
  for l in lines {
    if l == "" {
      if items.len() > 0 and items.last() != parbreak() { items.push(parbreak()) }
    } else {
      items.push(l)
    }
  }
  if items.len() > 0 and items.last() == parbreak() { items = items.slice(0, -1) }
  (ref: ref, items: items)
}

#let callResp(form: "Responsive Psalm", leader: "p", people: "c", space: true, body) = {
  let header = form == "Responsive Psalm"
  let data = if type(body) == str {
    _items-from-str(body, header)
  } else if body.func() == raw {
    _items-from-str(body.text, header)
  } else if header {
    let p = _split-passage(body)
    (ref: p.ref, items: _group-lines(p.rest))
  } else {
    (ref: "", items: _group-lines(_trim(_leaves(body).filter(c => not _is-version(c)))))
  }

  if header { _passage-header(form, data.ref) }

  let i = 0
  for it in data.items {
    if it == parbreak() {
      v(1em)
    } else {
      PnC(if calc.even(i) { leader } else { people })[#it]
      i += 1
    }
  }
  standSpace(space: space)
}

// ---- planning sections ------------------------------------------------------
// NOTE: scripture() still reads Logos "readings of the week" by scraping each
// piece's text; that logic is carried over unchanged. Only the way the pieces
// are collected changed (_leaves instead of body.fields()).
#let scripture(body, display: true) = {
  if display == true {
    for value in _leaves(body) {
      if value != [] {
        if value != [(if available)] {
          let string = repr(value)
          // Remove unwanted text
          let clean = string.replace("Open in Logos Bible Software", "")
            .replace("(if available)", "")
            .replace("[", "", count: 5)
            .replace("]", "", count: 5)
          // Format text
          if not clean == " " {
            if clean == "Advent" or clean == "Christmas" or clean == "Epiphany" or clean == "Lent" or clean == "Easter" or clean == "Pentecost" or clean == "Trinity" {
              heading(clean)
            } else if clean.contains(regex("[0-9]+-[A-Za-z]+")) {
              v(0.1em)
              clean + "  "
            } else if clean.contains("Sunday") or clean.contains("Wednesday") or clean.contains("Thursday") or clean.contains("Friday") or clean.contains("Christmas") or clean.contains("Epiphany") or clean.contains("Pentecost") or clean.contains("Transfiguration") or clean.contains("Thanksgiving") or clean.contains("Saints") or clean.contains("Reformation") {
              if clean.contains("Christmas Day") or clean.contains("Midnight") or clean.contains("Saints") or clean.contains("Reformation") {
                "\n"
                h(5%)
                strong(clean) + "\n"
                h(8%)
              } else {
                strong(clean) + "\n"
                h(8%)
              }
            } else if clean.contains(regex("[A-Za-z]+\\s")) {
              "  " + clean
            } else {
              clean
            }
          }
        }
      }
    }
  }
}

#let music(notes: "", opening: "Title of Song", praise: "Title of Song", sermon: "Title of Song", dist: "Title of Song", closing: "Title of Song", display: true) = {
  if display == true {
    pad(left: 0%)[== Music]
    if notes != "" {
      [
        #align(left)[#notes]
      ]
    }
    [
      #set par(hanging-indent: 4em)
      #v(-5pt)
      #h(4%)
      #emph("Opening Hymn:  ") #opening
      #v(-5pt)
      #h(4%)
      #emph("Hymn of Praise:  ") #praise
      #v(-5pt)
      #h(4%)
      #emph("Sermon Hymn:  ") #sermon
      #v(-5pt)
      #h(4%)
      #emph("Distribution Hymns:  ") #dist
      #v(-5pt)
      #h(4%)
      #emph("Closing Hymn:  ") #closing
      #line(stroke: 1.1pt, start: (-5%, 0pt), length: 110%)
    ]
  }
}

// Sermon planning section. The default values are placeholders to show the
// expected content. If you leave them in, the sermon section will not be printed.
#let sermon(scripture: "The Bible",
            focus: "God's good work toward us.",
            function: "What the hearers should do, say or take away.",
            goal: "My purpose in this sermon.",
            malady: "The sin being addressed.",
            means: "How all of this should happen.",
            notes: "",
            display: true
          ) = {

  if display == true {
    pad(left: 0%)[
      == Sermon
    #line(length: 25%)
    ]
    [
      #set par(hanging-indent: 6em, )
      #v(-5pt)
      #h(8%)
      #emph("Text:  ") #scripture
    ]

    [
      #v(-5pt)
      #h(8%)
      #emph("Focus:  ") #focus
    ]

    [
      #v(-5pt)
      #h(8%)
      #emph("Function:  ") #function
    ]

    if goal != "My purpose in this sermon." {
      [
        #v(-5pt)
        #h(8%)
        #emph("Goal:  ") #goal
      ]
    }

    if malady != "The sin being addressed." {
      [
        #v(-5pt)
        #h(8%)
        #emph("Malady:  ") #malady
      ]
    }

    if means != "How all of this should happen." {
      [
        #v(-5pt)
        #h(8%)
        #emph("Means:  ") #means
      ]
    }

    if notes != "" {
      [
        #v(-18pt)
        === Notes
        #line(length: 50%)
        #v(-4pt)
        #align(center)[#notes]
      ]
    }
    line(length: 100%)
  }
}

// Planning section for the service setting. The default values are placeholders to show the expected content. If you leave them in, the setting section will not be printed.
#let setting(date: "", color: "Green", setting: "Traditional", communion: "TBD", notes: "", display: true) = {
  if display == true {
    let fill
    let letters = white
    let content = ""
    // Decide season color (case-insensitive)
    let key = lower(color)
    if key == "green" {
      fill = olive
    } else if key == "blue" {
      fill = blue
    } else if key == "purple" {
      fill = rgb("#7d3c98")
    } else if key == "white" {
      fill = white
      letters = black
    } else if key == "red" {
      fill = rgb("#cd6155")
    } else if key == "black" {
      fill = black
    } else {
      panic("setting(): unknown color \"" + color + "\". Use Green, Blue, Purple, White, Red or Black.")
    }
    // Decide what values are present
    if date != "" {
      content += date
    }
    if content == "" {
      content += setting
    } else {
      if setting != "" {
        content += " - " + setting
      }
    }
    if communion != "" {
      content += " - " + communion
    }

    v(-4.7em)
    align(start, pad(left: -7%, text(size: 20pt, baseline: 2.363em)[#sym.harpoon.lb]))
    align(end, pad(right: -7%, text(size: 20pt, baseline: 1.144em)[#sym.harpoon]))
    line(stroke: 1.1pt, start: (-5%, 0pt), length: 110%)
    v(-1.15em)
    rect(width: 100%, inset: 0.7em, fill: fill, radius: (bottom: 20%), stroke: 0.5pt)[
      #text(fill: letters, weight: "bold")[
        #content \
        #notes
      ]
    ]
  }
}

// Three small crosses, centred, followed by a column break. Close each
// service block with it. In a two-column page the next block starts in the
// next column; in a single-column page it starts on the next page.
#let end(display: true) = {
  if display == true {
    align(center)[
    #v(0.4em)
    #sym.maltese
    #h(10%)
    #sym.maltese
    #h(10%)
    #sym.maltese
    #colbreak()
  ]
  }
}