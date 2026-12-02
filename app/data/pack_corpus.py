from __future__ import annotations

from dataclasses import dataclass

from models import Level


@dataclass(frozen=True)
class CorpusWord:
    """Palabra del banco lexico con sus metadatos pedagogicos."""

    word: str
    clue_en: str
    example: str
    source: str
    static_hint: str
    level: Level = Level.A1


@dataclass(frozen=True)
class CorpusBlock:
    """Bloque tematico que agrupa palabras para generar minicrucigramas."""

    block_id: str
    title: str
    theme: str
    order: int
    description: str
    words: tuple[CorpusWord, ...]


@dataclass(frozen=True)
class CorpusPack:
    """Corpus completo de un pack modular listo para generar grillas."""

    pack_id: str
    level: Level
    title: str
    version: int
    blocks: tuple[CorpusBlock, ...]


def _word(
    word: str,
    clue_en: str,
    example: str,
    source: str = "Oxford 3000",
    static_hint: str | None = None,
) -> CorpusWord:
    return CorpusWord(
        word=word,
        clue_en=clue_en,
        example=example,
        source=source,
        static_hint=static_hint or clue_en,
    )


_DAILY_LIFE_WORDS: tuple[CorpusWord, ...] = (
    _word("SUN", "The bright star that gives us light during the day.", "The sun is hot today."),
    _word(
        "CUP",
        "A small container with a handle that you drink from.",
        "I drink tea from a cup.",
    ),
    _word("BED", "Furniture where you sleep at night.", "I go to bed at nine."),
    _word("BAG", "A soft container used to carry things.", "My bag is on the chair."),
    _word(
        "BOX",
        "A container with straight sides and usually a lid.",
        "The toys are in a box.",
    ),
    _word(
        "KEY",
        "A small metal object that opens a door.",
        "This key opens my house.",
        "teacher-authored",
    ),
    _word(
        "DESK",
        "A table where you write, read, or study.",
        "My books are on the desk.",
    ),
    _word(
        "CHAIR",
        "Furniture with a seat and a back for one person.",
        "Please sit on the chair.",
    ),
    _word(
        "TABLE",
        "Furniture with a flat top and legs.",
        "Dinner is on the table.",
    ),
    _word(
        "DOOR",
        "The part of a room you open to go in or out.",
        "Please close the door.",
    ),
    _word(
        "LAMP",
        "A thing that gives light in a room.",
        "Turn on the lamp.",
        "teacher-authored",
    ),
    _word(
        "MILK",
        "A white drink that comes from cows.",
        "I drink milk in the morning.",
    ),
    _word(
        "RICE",
        "Small white grains that you cook and eat.",
        "We eat rice with fish.",
    ),
    _word(
        "EGG",
        "A round food with a shell that comes from a bird.",
        "I eat an egg for breakfast.",
    ),
    _word(
        "FORK",
        "A tool with points used to eat food.",
        "Use a fork for the salad.",
        "teacher-authored",
    ),
    _word(
        "PLATE",
        "A flat dish for serving food.",
        "The plate is on the table.",
        "teacher-authored",
    ),
    _word("HOUSE", "A building where people live.", "We live in a small house."),
    _word(
        "BREAD",
        "A food made from flour and baked in an oven.",
        "I buy bread every day.",
    ),
    _word(
        "CLOCK",
        "A machine that shows the time.",
        "The clock is on the wall.",
        "teacher-authored",
    ),
    _word(
        "SPOON",
        "A tool with a round end used to eat soup.",
        "Eat the soup with a spoon.",
        "teacher-authored",
    ),
)


_FOOD_WORDS: tuple[CorpusWord, ...] = (
    _word(
        "APPLE",
        "A round fruit that can be red or green.",
        "I eat an apple every day.",
    ),
    _word(
        "BREAD",
        "A food made from flour and baked in an oven.",
        "She buys fresh bread.",
    ),
    _word(
        "WATER",
        "A clear liquid that people drink.",
        "Please drink some water.",
    ),
    _word(
        "MILK",
        "A white drink that comes from cows.",
        "We have milk for breakfast.",
    ),
    _word(
        "RICE",
        "Small white grains that you cook and eat.",
        "Rice is ready.",
    ),
    _word(
        "EGG",
        "A round food with a shell that comes from a bird.",
        "The egg is hot.",
    ),
    _word(
        "CAKE",
        "A sweet food made with flour, eggs, and sugar.",
        "We eat cake at parties.",
    ),
    _word(
        "FISH",
        "An animal that lives in water and can be eaten.",
        "Fish is good for dinner.",
    ),
    _word(
        "MEAT",
        "Food that comes from animals.",
        "He does not eat meat.",
    ),
    _word(
        "SOUP",
        "A hot liquid food made from vegetables or meat.",
        "Soup is warm.",
    ),
    _word(
        "LEMON",
        "A yellow fruit with a sour taste.",
        "The lemon is very sour.",
    ),
    _word(
        "JUICE",
        "A drink made from fruit.",
        "I like orange juice.",
        "teacher-authored",
    ),
    _word(
        "SALAD",
        "A cold dish of vegetables, often with leaves.",
        "We have salad with lunch.",
        "teacher-authored",
    ),
    _word(
        "TEA",
        "A hot drink made from leaves.",
        "She drinks tea at five.",
    ),
    _word(
        "JAM",
        "A sweet food made from fruit, spread on bread.",
        "Put jam on the toast.",
        "teacher-authored",
    ),
    _word(
        "CORN",
        "A yellow vegetable that grows on a tall plant.",
        "We cook corn in water.",
    ),
    _word(
        "PEAR",
        "A sweet fruit that is green or yellow.",
        "The pear is soft.",
        "teacher-authored",
    ),
    _word(
        "PLUM",
        "A small round fruit that is purple or red.",
        "This plum is sweet.",
        "teacher-authored",
    ),
    _word(
        "BEAN",
        "A seed from a plant that you can eat.",
        "I like green beans.",
        "teacher-authored",
    ),
    _word(
        "TOAST",
        "Bread that is heated until it is brown.",
        "I eat toast with jam.",
        "teacher-authored",
    ),
)


_NATURE_WORDS: tuple[CorpusWord, ...] = (
    _word(
        "CAT",
        "A small animal that often lives with people.",
        "The cat is on the bed.",
    ),
    _word(
        "DOG",
        "A friendly animal that often lives with people.",
        "My dog likes to run.",
    ),
    _word(
        "BIRD",
        "An animal with feathers and wings.",
        "A bird is in the tree.",
    ),
    _word(
        "FISH",
        "An animal that lives in water.",
        "The fish is in the lake.",
    ),
    _word(
        "FROG",
        "A small green animal that jumps and lives near water.",
        "The frog jumps well.",
    ),
    _word(
        "BEAR",
        "A big strong animal with thick fur.",
        "The bear sleeps in winter.",
    ),
    _word(
        "LION",
        "A big wild cat with a loud roar.",
        "The lion is strong.",
    ),
    _word(
        "DUCK",
        "A bird that swims on water.",
        "The duck is on the lake.",
    ),
    _word(
        "TREE",
        "A tall plant with a trunk and leaves.",
        "The tree is very old.",
    ),
    _word(
        "SUN",
        "The bright star that gives us light during the day.",
        "The sun is hot today.",
    ),
    _word(
        "RAIN",
        "Water that falls from the sky in drops.",
        "The rain is cold.",
    ),
    _word(
        "MOON",
        "The bright object that shines in the night sky.",
        "The moon is full.",
    ),
    _word(
        "STAR",
        "A small light that shines in the night sky.",
        "One star is very bright.",
    ),
    _word(
        "LAKE",
        "A large area of water with land around it.",
        "We swim in the lake.",
    ),
    _word(
        "HILL",
        "A small mountain or a high area of land.",
        "The house is on a hill.",
    ),
    _word(
        "ROSE",
        "A flower with a sweet smell and thorns.",
        "The rose is red.",
        "teacher-authored",
    ),
    _word(
        "GOAT",
        "An animal with horns that lives on a farm.",
        "The goat eats grass.",
        "teacher-authored",
    ),
    _word(
        "WOLF",
        "A wild animal like a dog that lives in groups.",
        "The wolf is in the forest.",
    ),
    _word(
        "SNAKE",
        "A long animal with no legs that moves on the ground.",
        "The snake is long.",
    ),
    _word(
        "HORSE",
        "A large animal that people can ride.",
        "The horse runs fast.",
    ),
    _word(
        "SHEEP",
        "A farm animal with thick wool.",
        "The sheep is white.",
    ),
)


_SCHOOL_WORDS: tuple[CorpusWord, ...] = (
    _word(
        "BOOK",
        "A set of pages with words that you read.",
        "I read a book at night.",
    ),
    _word(
        "PEN",
        "A tool for writing with ink.",
        "Can I use your pen?",
    ),
    _word(
        "BAG",
        "A soft container used to carry things.",
        "My school bag is heavy.",
    ),
    _word(
        "DESK",
        "A table where you write, read, or study.",
        "My books are on the desk.",
    ),
    _word(
        "NOTE",
        "A short written message or words you write down.",
        "I write a note to my friend.",
        "teacher-authored",
    ),
    _word(
        "PAGE",
        "One side of a sheet in a book.",
        "Open the book to page ten.",
    ),
    _word(
        "NAME",
        "The word that you use to call a person or thing.",
        "My name is Ana.",
    ),
    _word(
        "GIRL",
        "A young female person.",
        "The girl is reading.",
    ),
    _word(
        "BOY",
        "A young male person.",
        "The boy is playing.",
    ),
    _word(
        "MAN",
        "An adult male person.",
        "The man is tall.",
    ),
    _word(
        "WOMAN",
        "An adult female person.",
        "The woman is a teacher.",
    ),
    _word(
        "CLASS",
        "A group of students who learn together.",
        "Our class is small.",
    ),
    _word("CHILD", "A young person.", "The child is happy."),
    _word(
        "AUNT",
        "The sister of your mother or father.",
        "My aunt lives near us.",
    ),
    _word(
        "UNCLE",
        "The brother of your mother or father.",
        "My uncle is kind.",
    ),
    _word(
        "PAPER",
        "A thin material used for writing or printing.",
        "I need some paper and a pen.",
    ),
    _word(
        "RULER",
        "A tool with marks used to measure or draw lines.",
        "The ruler is on the desk.",
        "teacher-authored",
    ),
    _word(
        "CHALK",
        "A soft white stick used for writing on a board.",
        "The teacher holds chalk.",
        "teacher-authored",
    ),
    _word(
        "TABLE",
        "Furniture with a flat top and legs.",
        "Our books are on the table.",
    ),
    _word(
        "TEAM",
        "A group of people who work or play together.",
        "Our team is ready.",
    ),
)


A1_PACK_1: CorpusPack = CorpusPack(
    pack_id="A1-P01",
    level=Level.A1,
    title="A1 Starter Pack 1",
    version=1,
    blocks=(
        CorpusBlock(
            block_id="A1-P01-B01",
            title="Daily life",
            theme="Daily life",
            order=1,
            description="Everyday objects and rooms at home.",
            words=_DAILY_LIFE_WORDS,
        ),
        CorpusBlock(
            block_id="A1-P01-B02",
            title="Food and drinks",
            theme="Food",
            order=2,
            description="Common foods and drinks for beginners.",
            words=_FOOD_WORDS,
        ),
        CorpusBlock(
            block_id="A1-P01-B03",
            title="Animals and nature",
            theme="Nature",
            order=3,
            description="Familiar animals, plants, and weather.",
            words=_NATURE_WORDS,
        ),
        CorpusBlock(
            block_id="A1-P01-B04",
            title="People and school",
            theme="School",
            order=4,
            description="People, school objects, and classroom words.",
            words=_SCHOOL_WORDS,
        ),
    ),
)
