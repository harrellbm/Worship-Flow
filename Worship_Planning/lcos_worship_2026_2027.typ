#import "worshipPlanning.typ": *
#set page(
  paper: "us-letter",
  flipped: true,
  numbering: (..nums) =>
    text(size: 0.8em, baseline: -0pt, "\u{2720}  ")
    + nums.pos().map(str).join(" of ")
    + text(size: 0.8em, baseline: -0pt, "  \u{2720}"),
)
#show link: underline

#let displaySet = true
#let displayScrip = true
#let displaySermon = false
#let displayMusic = true
#let displayReading = true
#let displayGospel = true
#let displayEnd = true

// Date, bold service name, then the readings indented on the next line.
// Used instead of the library's scripture(), which only bolds certain words.
#let readings(date, name, ..passages) = if displayScrip {
  block({
    date
    h(0.6em)
    strong(name)
    if passages.pos().len() > 0 {
      linebreak()
      h(8%)
      passages.pos().join(h(0.6em))
    }
  })
}


// ------------------------------ Start Next Service --------------------------------
= Christmas
#setting(date: "3 January", color: "White", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("3-Jan", "Second Sunday after Christmas", "1 Kings 3:4-15", "Ephesians 1:3-14", "Luke 2:40-52")

== Responsive Psalm Reading
Psalm 119:97-104

== Collect
Almighty God, You have poured into our hearts the true Light of Your incarnate Word. Grant that this Light may shine forth in our lives; through the same Jesus Christ, Your Son, our Lord, who lives and reigns with You and the Holy Spirit, one God, now and forever. (L10)

== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "Come, Thou Fount of Every Blessing - LSB 686",
  praise: "This is the Feast - LSB p.171",
  sermon: "Of the Father's Love Begotten - LSB 384",
  dist: "Take My Life and Let It Be - LSB 783, Go, My Children, with My Blessing - LSB 922, Hail to the Lord's Anointed - LSB 398",
  closing: "Once in Royal David's City - LSB 376",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Epiphany
#setting(date: "10 January", color: "White", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("10-Jan", "The Feast Epiphany Observed", "Isaiah 60:1-6", "Ephesians 3:1-12", "Matthew 2:1-12")

== Collect
O God, by the leading of a star You made known Your only-begotten Son to the Gentiles. Lead us, who know You by faith, to enjoy in heaven the fullness of Your divine presence; through the same Jesus Christ, our Lord, who lives and reigns with You and the Holy Spirit, one God, now and forever. (L11)

== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "What child is this, who, laid to rest - LSB 370",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "Angels from the realms of glory - LSB 367",
  dist: "NonCommunion",
  closing: "Gentle Mary laid her child - LSB 374",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "17 January", color: "White", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("17-Jan", "Second Sunday after the Epiphany", "1 Samuel 3:1-20", "1 Corinthians 6:12-20", "John 1:43-51")

== Collect
Almighty and everlasting God, who governs all things in heaven and on earth, mercifully hear the prayers of Your people and grant us Your peace through all our days; through Jesus Christ, Your Son, our Lord, who lives and reigns with You and the Holy Spirit, one God, now and forever. (L14)

== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "24 January", color: "White", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("24-Jan", "Third Sunday after the Epiphany", "Jonah 3:1-5, 10", "1 Corinthians 7:29-35", "Mark 1:14-20")

== Responsive Psalm Reading
Psalm 62:1-12

== Collect
Almighty and everlasting God, mercifully look upon our infirmities and stretch forth the hand of Your majesty to heal and defend us; through Jesus Christ, Your Son, our Lord, who lives and reigns with You and the Holy Spirit, one God, now and forever. (L15)

== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "Days of Elijah",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "Let us ever walk with Jesus - LSB 685",
  dist: "NonCommunion",
  closing: "A mighty fortress is our God - LSB 657",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "31 January", color: "White", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "5th Sunday")
#readings("31-Jan", "Fourth Sunday after the Epiphany", "Deuteronomy 18:15-20", "1 Corinthians 8:1-13", "Mark 1:21-28")

== Responsive Psalm Reading
Psalm 111:1-10

== Collect
Almighty God, You know we live in the midst of so many dangers that in our frailty we cannot stand upright. Grant strength and protection to support us in all dangers and carry us through all temptations; through Jesus Christ, Your Son, our Lord, who lives and reigns with You and the Holy Spirit, one God, now and forever. (L16)

== Children's Message
- Led by Pastor

#music(
  notes: "",
  opening: "Days of Elijah",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "All the earth with joy is sounding - LSB 462",
  dist: "NonCommunion",
  closing: "Son of God, eternal Savior - LSB 842",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "7 February", color: "White", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("7-Feb", "Transfiguration of our Lord", "2 Kings 2:1-12", "2 Corinthians 3:12-18, 4:1-6", "Mark 9:2-9")

== Collect
O God, in the glorious transfiguration of Your beloved Son You confirmed the mysteries of the faith by the testimony of Moses and Elijah. In the voice that came from the bright cloud You wonderfully foreshowed our adoption by grace. Mercifully make us co-heirs with the King in His glory and bring us to the fullness of our inheritance in heaven; through the same Jesus Christ, our Lord, who lives and reigns with You and the Holy Spirit, one God, now and forever. (L21)

== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "Days of Elijah",
  praise: "This is the Feast - LSB p.171",
  sermon: "O wonderous type! O vision fair - LSB 413",
  dist: "When I Survey the Wondrous Cross LSB 425, Jesus Sinners Doth Receive - LSB 609, Father Welcomes - LSB 605",
  closing: "I want to walk as a child of the light - LSB 411",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Ash Wednesday
#setting(date: "10 February", color: "Black", setting: "Ash Wednesday", communion: "Non-Communion", display: displaySet,
  notes: "Wednesday")
#readings("10-Feb", "Ash Wednesday", "Joel 2:12-19", "2 Corinthians 5:20 - 6:10", "Matthew 6:1-6, 16-21")

== Responsive Psalm Reading
Psalm 51:1-19

== Collect


== Children's Message
- Led by Pastor

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Lent
#setting(date: "14 February", color: "Purple", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("14-Feb", "First Sunday in Lent", "Genesis 22:1-18", "James 1:12-18", "Mark 1:9-15")

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Lent Midweek
#setting(date: "17 February", color: "Purple", setting: "Service of Light", communion: "Non-Communion", display: displaySet,
  notes: "Wednesday Midweek")
#readings("17-Feb", "Midweek Lent")

#end()

// ------------------------------ Start Next Service --------------------------------
= Lent
#setting(date: "21 February", color: "Purple", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("21-Feb", "Second Sunday in Lent", "Genesis 17:1-7, 15-16", "Romans 5:1-11", "Mark 8:27-38")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Lent Midweek
#setting(date: "24 February", color: "Purple", setting: "Service of Light", communion: "Non-Communion", display: displaySet,
  notes: "Wednesday Midweek")
#readings("24-Feb", "Midweek Lent")

#end()

// ------------------------------ Start Next Service --------------------------------
= Lent
#setting(date: "28 February", color: "Purple", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("28-Feb", "Third Sunday in Lent", "Exodus 20:1-17", "1 Corinthians 1:18-31", "John 2:13-25")

== Responsive Psalm Reading
Psalm 19:1-14

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Lent Midweek
#setting(date: "3 March", color: "Purple", setting: "Service of Light", communion: "Non-Communion", display: displaySet,
  notes: "Wednesday Midweek")
#readings("3-Mar", "Midweek Lent")

#end()

// ------------------------------ Start Next Service --------------------------------
= Lent
#setting(date: "7 March", color: "Purple", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("7-Mar", "Fourth Sunday in Lent", "Numbers 21:4-9", "Ephesians 2:1-10", "John 3:14-21")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "This is the Feast - LSB p.171",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Lent Midweek
#setting(date: "10 March", color: "Purple", setting: "Service of Light", communion: "Non-Communion", display: displaySet,
  notes: "Wednesday Midweek")
#readings("10-Mar", "Midweek Lent")

#end()

// ------------------------------ Start Next Service --------------------------------
= Lent
#setting(date: "14 March", color: "Purple", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("14-Mar", "Fifth Sunday in Lent", "Jeremiah 31:31-34", "Hebrews 5:1-10", "Mark 10:32-45")

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Lent Midweek
#setting(date: "17 March", color: "Purple", setting: "Service of Light", communion: "Non-Communion", display: displaySet,
  notes: "Wednesday Midweek")
#readings("17-Mar", "Midweek Lent")

#end()

// ------------------------------ Start Next Service --------------------------------
= Palm Sunday
#setting(date: "21 March", color: "Purple", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("21-Mar", "Palm Sunday", "Zechariah 9:9-12", "Philippians 2:5-11", "Mark 14:1 - 15:47")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Maundy Thursday
#setting(date: "25 March", color: "White", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "Thursday")
#readings("25-Mar", "Maundy Thursday", "Exodus 12:1-14", "1 Corinthians 10:16-17, 11:23-32", "Mark 14:12-26")

== Responsive Psalm Reading
Psalm 116:12-19

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "This is the Feast - LSB p.171",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Good Friday
#setting(date: "26 March", color: "Black", setting: "Service of the Seven Words", communion: "Non-Communion", display: displaySet,
  notes: "Friday")
#readings("26-Mar", "Good Friday", "Isaiah 52:13-53:12", "Hebrews 4:14-16, 5:7-9", "John 18:1-19:42")

== Responsive Psalm Reading
Psalm 31:1-24

== Collect


== Children's Message
- Led by Pastor

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Easter
#setting(date: "28 March", color: "White", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("28-Mar", "Easter Sunrise", "Exodus 15:1–11", "1 Corinthians 5:6b–8", "John 20:1–18")

== Responsive Psalm Reading
Psalm 118:15–29

== Collect


== Children's Message
- Led by Pastor

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "28 March", color: "White", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "4th Sunday")
#readings("28-Mar", "Easter Sunday", "Isaiah 25:6-9", "1 Corinthians 15:1-11", "Mark 16:1-8")

== Collect


== Children's Message
- Lay Led

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "4 April", color: "White", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("4-Apr", "Second Sunday of Easter", "Acts 4:32-35", "1 John 1:1-2:2", "John 20:19-31")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "This is the Feast - LSB p.171",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "11 April", color: "White", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("11-Apr", "Third Sunday of Easter", "Acts 3:11-21", "1 John 3:1-7", "Luke 24:36-49")

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "18 April", color: "White", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("18-Apr", "Fourth Sunday of Easter", "Acts 4:1-12", "1 John 3:16-24", "John 10:11-18")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "25 April", color: "White", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("25-Apr", "Fifth Sunday of Easter", "Acts 8:26-40", "1 John 4:1-21", "John 15:1-8")

== Responsive Psalm Reading
Psalm 150:1-6

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "2 May", color: "White", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("2-May", "Sixth Sunday of Easter", "Acts 10:34-48", "1 John 5:1-8", "John 15:9-17")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "This is the Feast - LSB p.171",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "9 May", color: "White", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("9-May", "Ascension Day Observed", "Acts 1:1-11", "Ephesians 1:15-23", "Luke 24:44-53")

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Pentecost
#setting(date: "16 May", color: "Red", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("16-May", "Day of Pentecost", "Ezekiel 37:1-14", "Acts 2:1-21", "John 15:26-27; 16:4b-15")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Trinity
#setting(date: "23 May", color: "White", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("23-May", "Trinity Sunday", "Isaiah 6:1-8", "Acts 2:14a, 22-36", "John 3:1-17")

== Responsive Psalm Reading
Psalm 29:1-11

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Pentecost
#setting(date: "30 May", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "5th Sunday")
#readings("30-May", "2nd Sunday after Pentecost (prop4)", "Deuteronomy 5:12-15", "2 Corinthians 4:5-12", "Mark 2:23-28, 3:1-6")

== Responsive Psalm Reading
Psalm 81:1-10

== Collect


== Children's Message
- Led by Pastor

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "6 June", color: "Green", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("6-Jun", "3rd Sunday after Pentecost (prop5)", "Genesis 3:8-15", "2 Corinthians 4:13-5:1", "Mark 3:20-35")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "This is the Feast - LSB p.171",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "13 June", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("13-Jun", "4th Sunday after Pentecost (prop6)", "Ezekiel 17:22-24", "2 Corinthians 5:1-17", "Mark 4:26-34")

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "20 June", color: "Green", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("20-Jun", "5th Sunday after Pentecost (prop7)", "Job 38:1-11", "2 Corinthians 6:1-13", "Mark 4:35-41")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "27 June", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("27-Jun", "6th Sunday after Pentecost (prop8)", "Lamentations 3:22-33", "2 Corinthians 8:1-9, 13-15", "Mark 5:21-43")

== Responsive Psalm Reading
Psalm 30:1-12

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "4 July", color: "Green", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("4-Jul", "7th Sunday after Pentecost (prop9)", "Ezekiel 2:1-5", "2 Corinthians 12:1-10", "Mark 6:1-13")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "This is the Feast - LSB p.171",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "11 July", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("11-Jul", "8th Sunday after Pentecost (prop10)", "Amos 7:7-15", "Ephesians 1:3-14", "Mark 6:14-29")

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "18 July", color: "Green", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("18-Jul", "9th Sunday after Pentecost (prop11)", "Jeremiah 23:1-6", "Ephesians 2:11-22", "Mark 6:30-44")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "25 July", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("25-Jul", "10th Sunday after Pentecost (prop12)", "Genesis 9:8-17", "Ephesians 3:14-21", "Mark 6:45-56")

== Responsive Psalm Reading
Psalm 136:1-9

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "1 August", color: "Green", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("1-Aug", "11th Sunday after Pentecost (prop13)", "Exodus 16:2-15", "Ephesians 4:1-16", "John 6:22-35")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "This is the Feast - LSB p.171",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "8 August", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("8-Aug", "12th Sunday after Pentecost (prop14)", "1 Kings 19:1-8", "Ephesians 4:17-5:2", "John 6:35-51")

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "15 August", color: "Green", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("15-Aug", "13th Sunday after Pentecost (prop15)", "Proverbs 9:1-10", "Ephesians 5:6-21", "John 6:51-69")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "22 August", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("22-Aug", "14th Sunday after Pentecost (prop16)", "Isaiah 29:11-19", "Ephesians 5:22-33", "Mark 7:1-13")

== Responsive Psalm Reading
Psalm 14:1-7

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "29 August", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "5th Sunday")
#readings("29-Aug", "15th Sunday after Pentecost (prop17)", "Deuteronomy 4:1-2, 6-9", "Ephesians 6:10-20", "Mark 7:14-23")

== Responsive Psalm Reading
Psalm 119:129-136

== Collect


== Children's Message
- Led by Pastor

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "5 September", color: "Green", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("5-Sep", "16th Sunday after Pentecost (prop18)", "Isaiah 35:4-7a", "James 2:1-10, 14-18", "Mark 7:24-37")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "This is the Feast - LSB p.171",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "12 September", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("12-Sep", "17th Sunday after Pentecost (prop19)", "Isaiah 50:4-10", "James 3:1-12", "Mark 9:14-29")

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "19 September", color: "Green", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("19-Sep", "18th Sunday after Pentecost (prop20)", "Jeremiah 11:18-20", "James 3:13-4:10", "Mark 9:30-37")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "26 September", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("26-Sep", "19th Sunday after Pentecost (prop21)", "Numbers 11:4-6, 10-16, 24-29", "James 5:13-20", "Mark 9:38-50")

== Responsive Psalm Reading
Psalm 104:27-35

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "3 October", color: "Green", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("3-Oct", "20th Sunday after Pentecost (prop22)", "Genesis 2:18-25", "Hebrews 2:1-18", "Mark 10:2-16")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "This is the Feast - LSB p.171",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "10 October", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("10-Oct", "21st Sunday after Pentecost (prop23)", "Amos 5:6-7, 10-15", "Hebrews 3:12-19", "Mark 10:17-22")

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "17 October", color: "Green", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("17-Oct", "22nd Sunday after Pentecost (prop24)", "Ecclesiastes 5:10-20", "Hebrews 4:1-16", "Mark 10:23-31")

== Responsive Psalm Reading
Psalm 119:9-16

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "24 October", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("24-Oct", "23rd Sunday after Pentecost (prop25)", "Jeremiah 31:7-9", "Hebrews 7:23-28", "Mark 10:46-52")

== Responsive Psalm Reading
Psalm 126

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Reformation
#setting(date: "31 October", color: "Red", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "5th Sunday")
#readings("31-Oct", "Reformation", "Revelation 14:6-7", "Romans 3:19-28", "Matthew 11:12-19")

== Responsive Psalm Reading
Psalm 46:1-11

== Collect


== Children's Message
- Led by Pastor

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= All Saints
#setting(date: "7 November", color: "White", setting: "Traditional", communion: "Lord's Supper", display: displaySet,
  notes: "1st Sunday")
#readings("7-Nov", "All Saints", "Revelation 7:2-17", "1 John 3:1-3", "Matthew 5:1-12")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "This is the Feast - LSB p.171",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Pentecost
#setting(date: "14 November", color: "Green", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "2nd Sunday, Baptismal Remembrance")
#readings("14-Nov", "26th Sunday after Pentecost (prop28)", "Daniel 12:1-3", "Hebrews 10:11-25", "Mark 13:1-13")

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
#setting(date: "21 November", color: "Green", setting: "Praise", communion: "Lord's Supper", display: displaySet,
  notes: "3rd Sunday")
#readings("21-Nov", "Last Sunday after Pentecost (prop29)", "Daniel 7:9-10, 13-14", "Jude 1:20-25", "Mark 13:24-37")

== Collect


== Children's Message
- Led by Pastor

== First Communion Table Lyric Video
The Lamb of Sacrifice (Agnus Dei) - TSI

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Thanksgiving
#setting(date: "25 November", color: "Green", setting: "Thanksgiving", communion: "Non-Communion", display: displaySet,
  notes: "Thursday")
#readings("25-Nov", "Thanksgiving Day (USA)", "Deuteronomy 8:1-10", "Philippians 4:6-20", "Luke 17:11-19")

== Responsive Psalm Reading
Psalm 67:1-7

== Collect


== Children's Message
- Led by Pastor

#music(
  notes: "",
  opening: "",
  praise: "",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()

// ------------------------------ Start Next Service --------------------------------
= Advent
#setting(date: "28 November", color: "Blue", setting: "Traditional", communion: "Non-Communion", display: displaySet,
  notes: "4th Sunday")
#readings("28-Nov", "First Sunday in Advent", "Jeremiah 33:14-16", "1 Thessalonians 3:9-13", "Luke 19:28-40")

== Responsive Psalm Reading
Psalm 25:1-10

== Collect


== Children's Message
- Lay Led

#music(
  notes: "",
  opening: "",
  praise: "Gloria in Excelsis - LSB p. 204",
  sermon: "",
  dist: "NonCommunion",
  closing: "",
  display: displayMusic
)

#end()
