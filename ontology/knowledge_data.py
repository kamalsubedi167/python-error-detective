"""Domain knowledge for Python Error Detective.

This module holds the *authored content* (error categories, causes,
misconceptions, hints, examples).  ``build_ontology.py`` turns it into OWL
individuals.  The running application never imports this file: it reads
everything from the OWL file, so the ontology is the single source of truth.
"""

DIFFICULTY = {"Beginner": 1, "Intermediate": 2, "Advanced": 3}

CONCEPTS = {
    "Concept_Variables": "Creating and using variables (names bound to values).",
    "Concept_Scope": "Where a name is visible: local versus global scope.",
    "Concept_DataTypes": "Basic types (int, float, str, list) and what each can do.",
    "Concept_TypeConversion": "Converting between types with int(), float() and str().",
    "Concept_ListIndexing": "Zero-based positions and valid index ranges in lists.",
    "Concept_CodeBlocks": "Indentation-defined blocks under if, for, while and def.",
    "Concept_StatementSyntax": "Punctuation and delimiters that form valid statements.",
    "Concept_Conditions": "Boolean tests with comparison operators in if and while.",
}
# (concept, prerequisite)
CONCEPT_PREREQS = [
    ("Concept_Scope", "Concept_Variables"),
    ("Concept_TypeConversion", "Concept_DataTypes"),
    ("Concept_ListIndexing", "Concept_DataTypes"),
    ("Concept_Conditions", "Concept_StatementSyntax"),
]

# error category -> data.  IndentationError is modelled as a subclass of
# SyntaxError, mirroring Python's own exception hierarchy.
ERRORS = {
    "SyntaxError": dict(
        parent=None, difficulty="Beginner",
        description="The code breaks Python's grammar, so it cannot be parsed and nothing runs.",
        explanation="A SyntaxError is raised before any line runs, because Python must read the whole file first. The message points near the place where the grammar broke, which is sometimes one line after the real mistake.",
        solution="Read the line named in the message and the line above it, then check colons, brackets, quotation marks and operators.",
    ),
    "IndentationError": dict(
        parent="SyntaxError", difficulty="Beginner",
        description="A kind of SyntaxError caused by missing, extra or inconsistent indentation.",
        explanation="IndentationError is a subclass of SyntaxError in Python. Because indentation defines blocks, a missing, extra or uneven indent stops the program from being parsed.",
        solution="Indent each block body consistently, using four spaces per level and never mixing tabs with spaces.",
    ),
    "NameError": dict(
        parent=None, difficulty="Intermediate",
        description="A name is used that Python has not defined at that point in the program.",
        explanation="A NameError appears while the program is running, when it reaches a name that has no value yet. Because it is a run-time error, earlier lines may already have run.",
        solution="Make sure the name is assigned before it is used, spelled identically, and visible from where it is used.",
    ),
    "IndexError": dict(
        parent=None, difficulty="Intermediate",
        description="A position outside the valid range of a list, tuple or string is requested.",
        explanation="IndexError is raised at run time when you read a position that does not exist. Valid positions run from 0 to length minus one.",
        solution="Check the length before indexing, and remember the last valid index is len(items) - 1.",
    ),
    "TypeError": dict(
        parent=None, difficulty="Advanced",
        description="An operation is applied to a value whose type does not support it.",
        explanation="TypeError is raised at run time when an operator or function receives a type it cannot handle, for example adding text to a number.",
        solution="Check the type of each value with type(x) and convert explicitly with int(), float() or str().",
    ),
}

# cause id -> (error, description, [misconception ids])
CAUSES = {
    "C_MissingColon": ("SyntaxError", "A colon is missing at the end of an if, for, while, def or class line.", ["M_ColonOptional"]),
    "C_AssignInCondition": ("SyntaxError", "A single = appears inside an if or while condition.", ["M_AssignmentIsComparison"]),
    "C_UnbalancedDelimiter": ("SyntaxError", "A bracket, parenthesis or quotation mark is opened but never closed.", ["M_DelimitersAutoClose"]),
    "C_BlockBodyMissingIndent": ("IndentationError", "The body of a block is not indented under its header line.", ["M_BlockIndentOptional"]),
    "C_InconsistentIndent": ("IndentationError", "Indentation is uneven, extra, or mixes tabs and spaces.", ["M_IndentIsCosmetic"]),
    "C_NameNeverAssigned": ("NameError", "A name is read before it has been assigned, or is never assigned.", ["M_UseBeforeDefinition"]),
    "C_NameSpelledDifferently": ("NameError", "A name is spelled or capitalised differently from its definition.", ["M_SpellingCaseTolerated"]),
    "C_NameOutOfScope": ("NameError", "A function's local variable is used outside that function.", ["M_ScopeLeak"]),
    "C_IndexPastEnd": ("IndexError", "An index equals or exceeds the length of the sequence.", ["M_OffByOneIndex", "M_UncheckedIndexRange"]),
    "C_IncompatibleOperands": ("TypeError", "An operator joins values of incompatible types.", ["M_MixedTypeOperands", "M_InputIsNumber"]),
    "C_InvalidOperationOnValue": ("TypeError", "A value is called, indexed or iterated although its type does not allow it.", ["M_OperationUnsupportedByType"]),
}

# misconception id -> data
MISCONCEPTIONS = {
    "M_ColonOptional": dict(
        label="Colon treated as optional", error="SyntaxError", concept="Concept_StatementSyntax", difficulty="Beginner",
        description="The learner believes the colon at the end of an if, for, while or def line can be left out.",
        explanation="In Python a colon ends the header of a compound statement such as if, for, while or def. It tells Python that an indented block follows. Without it the parser cannot tell where the header stops, so it reports a SyntaxError instead of guessing.",
        hints=["Look at the end of the line that starts the block (if, for, while or def). Which character does Python expect there?",
               "Python is pointing at a header line. Compare its ending with a correct header such as: for i in range(3):",
               "Add a colon at the very end of the header line, then indent the lines that belong to it."],
        solution="Add ':' to the end of the if/for/while/def line, for example: if score >= 50:",
        example=dict(id="CE_ColonOptional", bad='score = 72\nif score >= 50\n    print("Pass")\n',
                     good='score = 72\nif score >= 50:\n    print("Pass")\n'),
        exercises=["EX01"]),
    "M_AssignmentIsComparison": dict(
        label="Assignment mistaken for comparison", error="SyntaxError", concept="Concept_Conditions", difficulty="Advanced",
        description="The learner writes a single = (assignment) where a test of equality (==) is needed.",
        explanation="A single = stores a value in a variable, whereas == asks whether two values are equal. A condition must produce True or False, so assigning inside an if or while condition is not allowed and Python raises a SyntaxError.",
        hints=["In a condition you ask a question rather than store a value. Which operator asks 'are these equal?'",
               "Check the operator inside the if or while condition. Is it assigning or comparing?",
               "Replace the single = in the condition with == (for example: if age == 18:)."],
        solution="Use == to compare inside conditions and keep = for assigning to variables.",
        example=dict(id="CE_AssignmentIsComparison", bad='age = 20\nif age = 18:\n    print("Exactly 18")\n',
                     good='age = 20\nif age == 18:\n    print("Exactly 18")\n'),
        exercises=["EX03"]),
    "M_DelimitersAutoClose": dict(
        label="Brackets and quotes assumed to close themselves", error="SyntaxError", concept="Concept_StatementSyntax", difficulty="Intermediate",
        description="The learner leaves a bracket, parenthesis or quotation mark unclosed, expecting Python to infer the end.",
        explanation="Every opening parenthesis, bracket, brace or quotation mark needs a matching closing one. Python does not infer where a group ends, so an unclosed delimiter makes everything after it part of one unfinished expression.",
        hints=["Count the opening and closing brackets on the reported line and the line before it. Do they match?",
               "Python usually reports the line where the bracket was opened, not where it should have been closed.",
               "Add the missing closing character, such as ), ] or }, or the closing quotation mark, where the expression should end."],
        solution="Match every opening bracket or quote with a closing one; an editor that highlights matching brackets helps.",
        example=dict(id="CE_DelimitersAutoClose", bad='total = (3 + 4) * (2 + 5\nprint(total)\n',
                     good='total = (3 + 4) * (2 + 5)\nprint(total)\n'),
        exercises=["EX02"]),
    "M_BlockIndentOptional": dict(
        label="Block body left unindented", error="IndentationError", concept="Concept_CodeBlocks", difficulty="Beginner",
        description="The learner writes the body of an if, for or def at the same level as its header.",
        explanation="Python marks blocks with indentation rather than braces. The lines after a header must be indented; otherwise the block is empty and Python raises an IndentationError.",
        hints=["Look at the line right after the header that ends in a colon. Does it start in a different column from the header?",
               "The line after the colon starts in the same column as the header, but a block body must be indented.",
               "Indent every line that belongs to the block by the same amount, normally four spaces."],
        solution="Indent the block body by four spaces under its header.",
        example=dict(id="CE_BlockIndentOptional", bad='for n in range(3):\nprint(n)\n',
                     good='for n in range(3):\n    print(n)\n'),
        exercises=["EX04"]),
    "M_IndentIsCosmetic": dict(
        label="Indentation treated as cosmetic", error="IndentationError", concept="Concept_CodeBlocks", difficulty="Intermediate",
        description="The learner varies indentation freely, mixes tabs and spaces, or indents lines that do not start a block.",
        explanation="In Python, indentation is part of the grammar because it groups statements. An extra indent, an indent that matches no earlier level, or mixed tabs and spaces break the structure and raise an IndentationError (or TabError).",
        hints=["Check that statements in the same block start in exactly the same column.",
               "One line is indented more or less than its neighbours. Align it with the other lines of its block.",
               "Use four spaces per level, never mix tabs and spaces, and align sibling statements exactly."],
        solution="Use consistent four-space indentation and set the editor to insert spaces for the Tab key.",
        example=dict(id="CE_IndentIsCosmetic", bad='def greet(name):\n    message = "Hi " + name\n      print(message)\ngreet("Sam")\n',
                     good='def greet(name):\n    message = "Hi " + name\n    print(message)\ngreet("Sam")\n'),
        exercises=["EX05", "EX06"]),
    "M_UseBeforeDefinition": dict(
        label="Name used before it is created", error="NameError", concept="Concept_Variables", difficulty="Beginner",
        description="The learner uses a variable before any assignment has run, assuming Python knows names in advance.",
        explanation="Python runs statements from top to bottom, and a name exists only after an assignment, def, import or loop has bound it. Using a name earlier raises a NameError, even if the assignment appears later in the file.",
        hints=["Python reads your code line by line. When this line runs, has the variable been given a value yet?",
               "Find the line where the name is first assigned. Is it above or below the line that uses it?",
               "Move the assignment above the first use, or assign a starting value before the name is used."],
        solution="Define (assign) the variable before using it, for example set total = 0 before the line that prints it.",
        example=dict(id="CE_UseBeforeDefinition", bad='print(total)\ntotal = 10\n',
                     good='total = 10\nprint(total)\n'),
        exercises=["EX07"]),
    "M_SpellingCaseTolerated": dict(
        label="Spelling and capitalisation treated as flexible", error="NameError", concept="Concept_Variables", difficulty="Intermediate",
        description="The learner writes a name with different spelling or capitalisation from where it was defined.",
        explanation="Python names are case-sensitive and must match exactly: Score, score and SCORE are three different names. A name that differs by one letter or capital is simply a name that was never defined.",
        hints=["Compare the name in the error with the name you created. Are they identical letter for letter, capital for capital?",
               "Look at the suggestion shown with the diagnosis: a very similar name already exists in your code.",
               "Rewrite the name so it matches the original definition exactly, including capitals and underscores."],
        solution="Use exactly the same spelling and capitalisation everywhere, and pick one naming style such as snake_case.",
        example=dict(id="CE_SpellingCaseTolerated", bad='Name = "Asha"\nprint("Hello, " + name)\n',
                     good='name = "Asha"\nprint("Hello, " + name)\n'),
        exercises=["EX08"]),
    "M_ScopeLeak": dict(
        label="Function variables assumed visible everywhere", error="NameError", concept="Concept_Scope", difficulty="Advanced",
        description="The learner uses outside a function a variable that was created inside it.",
        explanation="A variable assigned inside a function is local: it exists only while the function runs. Code outside the function cannot see it, so using it there raises a NameError. Values leave a function through return.",
        hints=["Where was this variable created: inside a function or outside? Who is allowed to see it?",
               "The variable is created inside a function. When that function finishes, its local variables disappear.",
               "Return the value from the function (return tax) and store it: tax = add_tax(50)."],
        solution="Return values from functions and assign the result to a variable in the calling code.",
        example=dict(id="CE_ScopeLeak", bad='def add_tax(price):\n    tax = price * 0.2\n    return price + tax\n\nadd_tax(50)\nprint(tax)\n',
                     good='def add_tax(price):\n    tax = price * 0.2\n    return price + tax\n\ntotal = add_tax(50)\nprint(total)\n'),
        exercises=["EX09"]),
    "M_OffByOneIndex": dict(
        label="Positions counted from 1, or length used as last index", error="IndexError", concept="Concept_ListIndexing", difficulty="Beginner",
        description="The learner expects list positions to start at 1, or treats the length as the last valid index.",
        explanation="List positions start at 0, so a list of three items has valid indexes 0, 1 and 2. Index 3, or index len(items), is one past the end and raises an IndexError.",
        hints=["How many items does the list have, and what is the first index? Write the valid indexes down.",
               "The index you used equals the length of the list. Valid indexes stop one short of the length.",
               "Use len(items) - 1 or -1 for the last item, and range(len(items)) when looping."],
        solution="Valid indexes are 0 to len-1; loop with range(len(items)) or iterate directly with: for item in items.",
        example=dict(id="CE_OffByOneIndex", bad='colours = ["red", "green", "blue"]\nprint(colours[3])\n',
                     good='colours = ["red", "green", "blue"]\nprint(colours[2])\n'),
        exercises=["EX10", "EX12"]),
    "M_UncheckedIndexRange": dict(
        label="Index assumed to exist", error="IndexError", concept="Concept_ListIndexing", difficulty="Intermediate",
        description="The learner reads an index without checking that the list is long enough, for example on an empty list.",
        explanation="An index is only valid when the list is long enough. Reading items[0] from an empty list, or an index larger than the length allows, raises an IndexError at run time.",
        hints=["Could this list be empty or shorter than you expect when this line runs?",
               "The list has fewer items than the index needs. Check its length before reading.",
               "Guard the access with: if len(items) > 0: (or: if items:) before using items[0]."],
        solution="Check len(items) (or the list's truthiness) before indexing, or use try/except IndexError when failure is expected.",
        example=dict(id="CE_UncheckedIndexRange", bad='queue = []\nfirst = queue[0]\nprint(first)\n',
                     good='queue = []\nif queue:\n    first = queue[0]\n    print(first)\n'),
        exercises=["EX11"]),
    "M_MixedTypeOperands": dict(
        label="Different types combined as if compatible", error="TypeError", concept="Concept_DataTypes", difficulty="Beginner",
        description="The learner joins or calculates with values of incompatible types, such as text and a number.",
        explanation="Operators work on specific combinations of types. The + sign joins text with text and adds numbers to numbers, but Python will not silently turn a number into text, so str + int raises a TypeError.",
        hints=["What type is each side of the + sign: text or number?",
               "One side is text (a str) and the other is a number. Python will not convert one automatically.",
               "Convert the number with str(...) when building text, or convert text with int(...) before calculating."],
        solution="Convert explicitly: str(items) when building text, int() or float() for arithmetic.",
        example=dict(id="CE_MixedTypeOperands", bad='items = 3\nmessage = "You have " + items + " items"\nprint(message)\n',
                     good='items = 3\nmessage = "You have " + str(items) + " items"\nprint(message)\n'),
        exercises=["EX13"]),
    "M_InputIsNumber": dict(
        label="input() assumed to return a number", error="TypeError", concept="Concept_TypeConversion", difficulty="Intermediate",
        description="The learner treats the result of input() as a number, but it is always text.",
        explanation="input() always returns a string, even when the user types digits. Arithmetic that mixes that string with a number raises a TypeError until you convert it with int() or float().",
        hints=["What type does input() give back when someone types 5: the number 5 or the text '5'?",
               "The variable comes from input(), so it holds text. The arithmetic needs a number.",
               "Wrap the call when you read the value: age = int(input('Age: '))."],
        solution="Convert input immediately: int(input(...)) or float(input(...)).",
        example=dict(id="CE_InputIsNumber", bad='age = input("Age: ")\nnext_year = age + 1\nprint(next_year)\n',
                     good='age = int(input("Age: "))\nnext_year = age + 1\nprint(next_year)\n'),
        exercises=["EX14"]),
    "M_OperationUnsupportedByType": dict(
        label="Operation applied to a type that cannot do it", error="TypeError", concept="Concept_DataTypes", difficulty="Advanced",
        description="The learner calls, indexes or iterates over a value whose type does not support that operation.",
        explanation="Each type supports specific operations. Round brackets call functions and square brackets index sequences. Using them on an int raises a TypeError such as 'int' object is not callable or not subscriptable.",
        hints=["What type of value does this variable hold? Does that type support what you are doing with it?",
               "You are using () or [] on a value that is a plain number. Numbers are neither functions nor sequences.",
               "Use the variable directly, use a list or string if you need positions, or rename a variable that hides a function."],
        solution="Check the type with type(x), use only operations that type supports, and never reuse function names as variable names.",
        example=dict(id="CE_OperationUnsupportedByType", bad='count = 5\nprint(count[0])\n',
                     good='count = [5]\nprint(count[0])\n'),
        exercises=["EX15"]),
}
