// The core formatting for liturgical blocks
#let endSpace = 0.7em
#let narrowSpace = -0.6em

// Note: For space parameter accepts true to add a space, false to leave the usual amount of space and none to narrow the space.

#let standSpace(space: true) = {
  if space == true {
    v(endSpace)
  } else if space == none {
    v(narrowSpace)
  }
}

//Template to autoformat readings of the week
#let addOrdEnding(chapter: " ") ={
  let last_digit = int(chapter.slice(-1))
  let suffix
  if last_digit == 1{
    if int(chapter) == 11 {
      suffix = "th"
    } else {
      suffix = "st"
    }
  } else if last_digit == 2{
    if int(chapter) == 12 {
      suffix = "th"
    } else {
      suffix = "nd"
    }
  } else if last_digit == 3 {
    if int(chapter) == 13 {
      suffix = "th"
    } else {
      suffix = "rd"
    }
  } else {
    suffix = "th"
  }
        
  str(chapter) + super(suffix)
}


#let LitLine(title:"", name:"", ref:"", space: true) = {
  grid( columns: 3, gutter: 0.25fr,
    [#text(size: 1.1em, style: "normal", weight: "bold")[#upper[#title]]],
    [#text(size: 1em,style: "italic", weight: "regular")[#name]],
    [#text(size: 1em,style: "italic", weight: "bold")[#ref]]
  )
  standSpace(space: space)  
}

#let PnC(PorC, body) = {
  /* Options:
  - p for simple pastor notation
  - c for simple congregation notation
  - l for simple leader notation
  - pa for spelled out pastor notation
  - pe for spelled out people notation
  - le for spelled out leader notation
  - r for spelled out reader notation
  - a for spelled out all notation
  - rs for spelled out general response
  - e for spelled out elder notation
  */
  if PorC == "p" {
    par(hanging-indent: 1.6em,
      text(weight:"regular", size: 1.3em, sym.PP + ":") + "  " + 
      text(weight:"regular", size: 1em, body) 
    )
    v(-0.5em)
  } else if PorC == "c" {
    par(hanging-indent: 1.6em,
      text(weight:"bold", size: 1.2em, $\u{212D}$ + ":") + "  " + 
      text(weight:"bold", size: 1em, body)
    )
  } else if PorC == "l" {
    par(hanging-indent: 1.6em,
      text(weight:"regular", size: 1.3em, sym.LL + ":") + "  " + 
      text(weight:"regular", style: "normal", size: 1em, body) 
    )
    v(-0.5em)
  } else if PorC == "pa" {
    par(hanging-indent: 4.4em,
      text(weight:"regular", size: 1.3em, sym.PP) + 
      text(weight:"regular", size: 1em, "astor:") + h(0.5em) +
      text(weight:"regular", size: 1em, body) 
    )
    v(-0.5em)
  } else if PorC == "pe" {
    par(hanging-indent: 4.6em,
      text(weight:"bold", size: 1.3em, sym.Rho) + 
      text(weight:"bold", size: 1em, "eople:") + h(0.4em) +
      text(weight:"bold", style: "normal", size: 1em, body)
    )
  } else if PorC == "le" {
    par(hanging-indent: 1.6em,
      text(weight:"regular", size: 1.3em, sym.LL) +
      text(weight:"regular", size: 1em, "eader:  ") + 
      text(weight:"regular", style: "normal", size: 1em, body) 
    )
    v(-0.5em)
  } else if PorC == "r" {
    par(hanging-indent: 1.6em,
      text(weight:"regular", size: 1.3em, sym.RR) +
      text(weight:"regular", size: 1em, "eader:  ") + 
      text(weight:"regular", style: "normal", size: 1em, body) 
    )
    v(-0.5em)
  } else if PorC == "a" {
    par(hanging-indent: 1.6em,
      text(weight:"bold", size: 1.3em, sym.Alpha) +
      text(weight:"bold", size: 1em, "ll:  ") + 
      text(weight:"bold", style: "normal", size: 1em, body) 
    )
    v(-0.5em)
  }  else if PorC == "rs" {
    par(hanging-indent: 1.6em,
      text(weight:"bold", size: 1.6em, sym.Re) +
      text(weight:"bold", size: 1em, "esponse:  ") + 
      text(weight:"bold", style: "normal", size: 1em, body) 
    )
  }  else if PorC == "e" {
    par(hanging-indent: 3.6em,
      text(weight:"regular", size: 1.4em, sym.Epsilon) +
      text(weight:"regular", size: 1em, "lder:  ") + 
      text(weight:"regular", style: "normal", size: 1em, body) 
    )
  }
}

#let instL(body) = {
    text(size: 0.9em, style: "italic", weight: "regular")[#body] 
    v(-0.5em)
}

#let instC(body) = {
  align(center,
    text(size: 0.9em, style: "italic", weight: "regular")[#body]
  )
}

#let callResp(form: "Responsive Psalm", leader: "p", people: "c", space: true, body) = {
  // Specifing the type as Responsive will render the psalm in respoinsve format
  // Specifying it as type "Psalm" or anything like that will default to a normal rendering of a reading
  let temp = ()
  for value in body.fields() {
    let flat = value.flatten()
    let flatTrim = flat.slice(1)
    
    if form == "Responsive Psalm" {
      // Trim title content from body of text
      flatTrim = flat.slice(5)
      //Psalm Title
      let title 
      let cleanTitle
      for value in flat.slice(2,5) {
        if value == [English Standard Version] or value == [ ]{
          continue
        }
        title += value
      }
      grid( columns: 3, gutter: 0.25fr,
        [#text(size: 1.1em, style: "normal", weight: "bold")[#upper[#form Reading]]],
        [],
        [#text(size: 1em,style: "italic", weight: "regular")[#title]]
      )
    }

    //Main Text
    // First process the text and build an array with the lines we want together
    let addEnding = false
    for value in flatTrim {
      if value != [ ] {
        if value == parbreak() {
          temp.push(parbreak())
        } else {
          let string = repr(value)
          //Remove unwanted text
          let clean = string.replace("English Standard Version","")
                        .replace("[","",count:1)
                        .replace("]","",count:1)
          if clean == "" {
            // Ignore unwanted lines
            continue
          } else if addEnding == true {
            // Logic to add rest of the line when a special characture has been handled
            let line = temp.pop()
            line += clean
            temp.push(line)
            addEnding = false
          } else if clean.contains("smartquote(double: false)")  {
            // Replace apostrophes and add the rest of the line
            let line = temp.pop()
            line += "'"
            temp.push(line)
            addEnding = true
          } else if clean.contains("[")  {
            let line = temp.pop()
            line += " ["
            temp.push(line)
            addEnding = true
          } else if clean.contains("]")  {
            let line = temp.pop()
            line += "] "
            temp.push(line)
            addEnding = true
          } else if clean.contains(":")  {
            let line = temp.pop()
            line += ": "
            temp.push(line)
            addEnding = true
          } else if clean.contains("\u{2720}")  {
            let line = temp.pop()
            line += " \u{2720} "
            temp.push(line)
            addEnding = true
          }  else if clean.contains(regex("^[A-Za-z]$")) or clean.contains(regex("^[a-z][.\"]$"))  {
          // check for single letters or single letter with a period or quote then add it to line unless it is early in a set of text
            if clean.len() <= 2 {
              let line
              if temp.len() > 0 {
                line = temp.pop()
              }
              line += clean
              temp.push(line)
            } else {
            temp.push(clean)
            } 
          } else {
            temp.push(clean)
          }
        }
      }
    }
  }
  // Then feed the array to the function to format and display it correctly
  let i = 1
  for value in temp {
    if value == parbreak() {
      v(1em)
    } else if calc.odd(i){
      PnC(leader)[#value]
      i += 1
    } else if calc.even(i) {
      PnC(people)[#value]
      i += 1
    }
  }
  standSpace(space: space)
}

#let reading(body, type: "General", intro: true, resp: true, leader: "l", people: "c", pageBk:true) = {
  for value in body.fields() {
    let flat = value.flatten()

 if (intro == true) {
    //Main Title
    let title 
    for value in flat.slice(2,8) {
      if value != [] {
        if value != [English Standard Version] {
          title += value
        }
      }
    }
    grid( columns: 2, gutter: 2fr,
      [#text(size: 1.1em, style: "normal", weight: "bold")[#upper[#type Reading]]],
      [#text(size: 1em,style: "italic", weight: "regular")[#title]]
    )
      //Opening Line
      for value in flat.slice(2,3) {
        // Reverse the string and then find where the space between the book title and chapeter number is. This changes with how many digets there are in a chapter number. Use it to set the ending point for slicing out the book title and chapter number
        let chapEnd = value.fields().text.rev()
        let digNum = chapEnd.position(" ")

        if type == "Psalm" {
          PnC(leader)[
            The #type reading comes from the #addOrdEnding(chapter: value.fields().text.slice(-digNum)) Psalm
          ]
        } else {
          PnC(leader)[
            The #type reading comes from the #addOrdEnding(chapter: value.fields().text.slice(-digNum)) chapter of #value.fields().text.slice(0,-digNum)
          ]
        }
      }
    
      v(0.1em)

      //Main Text
      for value in flat.slice(7) {
        if value != [] {
          if value != [English Standard Version]{
            value
          }
        }
      }
    } else {
      //Main Text
      for value in flat.slice(1) {
      if value != [] {
        if value != [English Standard Version]{
          value
          }
        }
      }
    }
  }
  v(0.1em)
  if (resp == true) {  
    PnC(leader)[This is the Word of the Lord.]
    PnC(people)[Thanks be to God.]
  }
  if (pageBk == true) {
    pagebreak()
  }
}

#let gospel(body, type: "Gospel", intro: true, leader: "p", people: "c", resp:true, pageBk:true) = {
  for value in body.fields() {
    let flat = value.flatten()

    if (intro == true) {
      //Main Title
      let ref 
      for value in flat.slice(2,8) {
        if value != [] {
          if value != [English Standard Version]{
            ref += value
          }
        }
      }
      let title = type
      if (type == "Psalm") {
        // Keep it Gospel reading if we are doing a Psalm based Gospel
        title = "Gospel"
      }
      grid( columns: 2, gutter: 2fr,
        [#text(size: 1.1em, style: "normal", weight: "bold")[#upper[#title Reading]]],
        [#text(size: 1em,style: "italic", weight: "regular")[#ref]]
      )

      if (type == "Gospel" or type == "Holy Gospel") {
      // Used if doing a normal gospel and want to intoduction
        //Opening Line
        for value in flat.slice(2,3) {
          // Reverse the string and then find where the space between the book title and chapeter number is. This changes with how many digets there are in a chapter number. Use it to set the ending point for slicing out the book title and chapter number
          let chapEnd = value.fields().text.rev()
          let digNum = chapEnd.position(" ")

          PnC(leader)[
            The #type according to St.     #value.fields().text.slice(0,-digNum) the #addOrdEnding(chapter: value.fields().text.slice(-digNum)) chapter.
            ]
          PnC(people)[Glory to You, O Lord.]
        }
        v(0.1em)
    
        //Main Text
        for value in flat.slice(7) {
          if value != [] {
            if value != [English Standard Version]{
              value
            }
          }
        } 
      } else if (type =="Psalm"){
      //Opening Line for Psalm gospel reading
        for value in flat.slice(2,3) {
          // Reverse the string and then find where the space between the book title and chapeter number is. This changes with how many digets there are in a chapter number. Use it to set the ending point for slicing out the book title and chapter number
          let chapEnd = value.fields().text.rev()
          let digNum = chapEnd.position(" ")

          PnC(leader)[
            The #title according to the      #addOrdEnding(chapter: value.fields().text.slice(-digNum)) 
            #value.fields().text.slice(0,-digNum).
            ]
          PnC(people)[Glory to You, O Lord.]
        }
        v(0.1em)
    
        //Main Text
        for value in flat.slice(7) {
          if value != [] {
            if value != [English Standard Version]{
              value
            }
          }
        } 
     } 
    } else {
      // No spoken introduction
      // Main Text
      for value in flat.slice(1) {
      if value != [] {
        if value != [English Standard Version]{
          value
          }
        }
      }
  } 
  v(0.1em)
  if (resp == true) {  
    PnC(leader)[This is the Gospel of the Lord.]
    PnC(people)[Praise to You, O Christ.]
  }
  if (pageBk == true) {
    pagebreak()
  }

}
} 

// Template to Autoformat Planning Sections
#let scripture(body, display: true) = {
  if display == true {
    for value in body.fields() {
      let flat = value.flatten()

      //Main Text
      for value in flat.slice(1) {
        if value != [] {
          if value != [(if available)]{
            let string = repr(value)
            //Remove unwanted text
            let clean = string.replace("Open in Logos Bible Software","")
              .replace("(if available)", "")
              .replace("[","",count:5)
              .replace("]","",count:5)
              // Format text
              if not clean == " "{
                if clean == "Advent" or clean == "Christmas" or clean == "Epiphany" or clean == "Lent" or clean == "Easter" or clean == "Pentecost" or clean == "Trinity" {
                  heading(clean)
                } else if clean.contains(regex("[0-9]+-[A-Za-z]+")) {
                  v(0.1em) 
                  clean + "  "
                } else if clean.contains("Sunday") or clean.contains("Wednesday") or clean.contains("Thursday") or clean.contains("Friday")or clean.contains("Christmas") or clean.contains("Epiphany") or clean.contains("Pentecost") or clean.contains("Transfiguration") or clean.contains("Thanksgiving") or clean.contains("Saints") or clean.contains("Reformation"){
                  if clean.contains("Christmas Day") or clean.contains("Midnight") or clean.contains("Saints") or clean.contains("Reformation") {
                    "\n" 
                    h(5%) 
                    strong(clean) + "\n"
                    h(8%)
                  } else {
                    strong(clean) + "\n"
                    h(8%)
                  }
                } else if clean.contains(regex("[A-Za-z]+\s")) {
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

#let sermon(text: "The Bible", 
            focus:"God's good work toward us.", 
            function: "What the hearers should do, say or take away.", 
            goal: "My purpose in this sermon.", 
            malady:"The sin being addressed.", 
            means:"How all of this should happen.", 
            notes: "",
            display: true
          ) = {

  if display == true {
    pad(left: 0%)[
      == Sermon
    #line(length:25%)
    ]
    [
      #set par(hanging-indent: 6em, )
      #v(-5pt)
      #h(8%)
      #emph("Text:  ") #text 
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
        #line(length:50%)
        #v(-4pt)
        #align(center)[#notes] 
      ]
    }
    line(length:100%)
  }
}

#let setting(date: "", color: "Green", setting: "Traditional", communion: "TBD", notes: "", display: true) ={
  if display == true {
    let fill
    let letters = white
    let content = ""
    // Decide season color
    if color == "Green" {
      fill = olive
    } else if color == "Blue" {
      fill = blue
    }else if color == "Purple" {
      fill = rgb("#7d3c98")
    } else if color == "White" {
      fill = white
      letters = black
    } else if color == "Red" {
      fill = rgb("#cd6155")
    } else if color == "Black" {
      fill = black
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
    align(start, pad(left: -7% , text(size: 20pt, baseline: 2.363em)[#sym.harpoon.lb]))
    align(end, pad(right: -7% , text(size: 20pt, baseline: 1.144em)[#sym.harpoon]))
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