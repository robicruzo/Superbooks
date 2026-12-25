"""Where verse, signs, lists and tables stand in the EPUB, which sets them all as ordinary paragraphs.

Each is (how its first line starts, how its last line starts), by file. A number in place of the last line
counts the lines, and one after it says how many make a stanza.
"""
VERSE = {
    102: [("Beasts of England", 28, 4)],
    108: [("Animal Farm, Animal", "Never through")], 109: [("Friend of fatherless", 21, 7)],
    124: [("Under the spreading", "Under the spreading chestnut tree.")], 125: [("Oranges and lemons, say", "You owe me")],
    130: [("It was only an", "They ‘ave"), ("They sye that", "They twist")], 134: [("‘Oranges and", "When I grow")],
    136: [("‘It was only", "They ‘ave"), ("‘They sye that", "They twist")],
    254: [("‘Cos I’m wise", "That’s soon")],
    255: [("With rue my", "In fields"), ("The sun burns", "And my knife"), ("They hand us", "To men who"), ("The diamond", "That weeps"), ("We are nothing", "Whose living"), ("To-morrow for", "On the flat")],
    257: [("Come the four", "If England")],
    258: [("The Italian soldier", "Shatters the")],
    259: [("If, drunk", "For frantic"), ("So it’s knock", "Follow me"), ("Cheer for", "And a rogue"), ("I ‘eard the", "An’ I thought"), ("An’ now the", "They moves"), ("Forward the", "Someone had"), ("White hands", "He travels")],
    262: [("Grant me", "Till Truth"), ("How many", "That loveliness"), ("Once when", "Staring upon"), ("The stream", "Our speculation")],
    264: [("Poor little", "And he’ll")], 269: [("Come where", "Come to the pub"), ("Two lovely", "Two lovely black eyes!")],
    271: [("See-saw, Margery Daw,", "Because he"), ("See-saw, Margery Daw,", "To sell her"), ("Solomon Grundy", "And that was"), ("There was a young lady of Portugal", "But declared"), ("On the Coast", "Of the Yonghy-Bonghy-Bò."),
          ("There was an Old Man of W", "So they"), ("There was an Old Person", "And escaped")],
    276: [("Downe lay", 16, 8), ("But gone she", "Hye nonny")],
    283: [("In Xanadu", "Enfolding"), ("The lights must", "Who have")],
    286: [("Riding down", "Tall and"), ("There suddenly", "In that")], 288: [("Dare to be", "Dare to make")],
    289: [("A happy vicar", "Was Smith")],
    290: [("It were a", "Then kill"), ("No, no, no", "That ebb"), ("But to the girdle", "Burning")],
}
SIGNS = {
    45: [("PASSION DRAMA", "(Pippin")], 55: [("IN EVER LOVING", "HE SLEEPS")], 57: [("P. W. H.", "ANTICHRIST")], 59: [("THE RAVENSCROFT", "PARTIES")], 61: [("BOOKSELLER", "MAGISTRATE")],
    64: [("WHAT ABOUT", "YOU?")], 90: [("THE KENNELS", "DOGS")], 91: [("WENDY", "HOME-MADE")],
}
LISTS = {
    103: [("1.Whatever", "7.All")], 95: [("A. To tell", "C. To let")], 257: [("1. Nationalisation of", "6. ")], 282: [("1. Germany", "4. The USSR")], 283: [("1. One is", "5. One is")],
    284: [("(i)", "(vi)")],
}
TABLES = {
    195: [("s. d.", "Total")], 197: [("per week", "Each child"), ("per week", "Children 3-5"), ("per week", "Any other")], 198: [("s. d.", "Total"), ("s. d.", "Total")],
    278: [("Bought (mostly", "Total"), ("£ s. d.", "Total")],
}
