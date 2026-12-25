(function () {
  "use strict";

  var CONTEXT_BY_CLUE = {
    "A small container with a handle that you drink from.": {
      sentence: "I drink tea from a cup.",
      emoji: "☕"
    },
    "A food made from flour and baked in an oven.": {
      sentence: "I buy bread every day.",
      emoji: "🍞"
    },
    "A small animal that often lives with people.": {
      sentence: "The cat sleeps on the sofa.",
      emoji: "🐱"
    },
    "A round fruit that grows on a tree.": {
      sentence: "I eat a red apple.",
      emoji: "🍎"
    },
    "The part of your body at the end of your arm with five fingers.": {
      sentence: "I raise my hand to answer.",
      emoji: "✋"
    },
    "A building where people live.": {
      sentence: "We live in a small house.",
      emoji: "🏠"
    },
    "Things people eat to live and grow.": {
      sentence: "We buy food at the market.",
      emoji: "🍽️"
    },
    "A person you like and trust.": {
      sentence: "My friend is very kind.",
      emoji: "🤝"
    },
    "The act of traveling from one place to another.": {
      sentence: "The journey was long and quiet.",
      emoji: "🧳"
    },
    "The ability to remember things.": {
      sentence: "I have a happy memory of that day.",
      emoji: "🧠"
    },
    "A place where people buy and sell things.": {
      sentence: "We go to the market on Sunday.",
      emoji: "🛒"
    },
    "The conditions of sun, rain, wind, or cold outside.": {
      sentence: "The weather is warm today.",
      emoji: "🌤️"
    },
    "Something difficult that you succeed in doing.": {
      sentence: "Finishing the race was a big achievement.",
      emoji: "🏆"
    },
    "Able to be trusted to work well.": {
      sentence: "My old car is very reliable.",
      emoji: "🔧"
    },
    "To guess an amount or value close to the real one.": {
      sentence: "Please estimate the number of chairs.",
      emoji: "📏"
    },
    "A particular way of seeing or thinking about something.": {
      sentence: "Try to see it from my perspective.",
      emoji: "👓"
    },
    "Having refined taste or complex, advanced qualities.": {
      sentence: "She has a sophisticated style.",
      emoji: "🎩"
    },
    "Able to recover quickly after difficulties.": {
      sentence: "Children are often very resilient.",
      emoji: "🌱"
    },
    "A very small difference in meaning, feeling, or appearance.": {
      sentence: "There is a nuance in that word.",
      emoji: "🎨"
    },
    "A situation with more than one possible meaning.": {
      sentence: "The answer has some ambiguity.",
      emoji: "❓"
    }
  };

  var EMOJI_BY_KEYWORD = [
    [/\bapple\b/i, "🍎"],
    [/\baunt\b/i, "👩"],
    [/\bbear\b/i, "🐻"],
    [/\bbean\b/i, "🫘"],
    [/\bbed\b/i, "🛏️"],
    [/\bbook\b/i, "📖"],
    [/\bboy\b/i, "👦"],
    [/\bbread\b/i, "🍞"],
    [/\bcake\b/i, "🎂"],
    [/\bcat\b/i, "🐱"],
    [/\bchair\b/i, "🪑"],
    [/\bchalk\b/i, "🖍️"],
    [/\bchild\b/i, "🧒"],
    [/\bcity\b/i, "🏙️"],
    [/\bclass\b/i, "🏫"],
    [/\bcorn\b/i, "🌽"],
    [/\bcup\b/i, "☕"],
    [/\bdesk\b/i, "🗄️"],
    [/\bdog\b/i, "🐶"],
    [/\bfish\b/i, "🐟"],
    [/\bfood\b/i, "🍽️"],
    [/\bfriend\b/i, "🤝"],
    [/\bfrog\b/i, "🐸"],
    [/\bhand\b/i, "✋"],
    [/\bhorse\b/i, "🐴"],
    [/\bhouse\b/i, "🏠"],
    [/\bjam\b/i, "🍓"],
    [/\bjuice\b/i, "🧃"],
    [/\bkey\b/i, "🔑"],
    [/\blamp\b/i, "💡"],
    [/\blemon\b/i, "🍋"],
    [/\bman\b/i, "👨"],
    [/\bmilk\b/i, "🥛"],
    [/\bmoon\b/i, "🌙"],
    [/\bpaper\b/i, "📄"],
    [/\bpear\b/i, "🍐"],
    [/\bpen\b/i, "🖊️"],
    [/\bplate\b/i, "🍽️"],
    [/\brice\b/i, "🍚"],
    [/\bruler\b/i, "📏"],
    [/\bsalad\b/i, "🥗"],
    [/\bsheep\b/i, "🐑"],
    [/\bsnake\b/i, "🐍"],
    [/\bstar\b/i, "⭐"],
    [/\bsun\b/i, "☀️"],
    [/\btable\b/i, "🍽️"],
    [/\btea\b/i, "🍵"],
    [/\bteam\b/i, "👥"],
    [/\btoast\b/i, "🍞"],
    [/\btrain\b/i, "🚆"],
    [/\btree\b/i, "🌳"],
    [/\buncle\b/i, "👨"],
    [/\bwater\b/i, "💧"],
    [/\bweather\b/i, "🌤️"],
    [/\bwolf\b/i, "🐺"],
    [/\bwoman\b/i, "👩"],
    [/\bmemory\b/i, "🧠"],
    [/\bjourney\b/i, "🧳"],
    [/\badvice\b/i, "💬"],
    [/\bmarket\b/i, "🛒"],
    [/\bachievement\b/i, "🏆"],
    [/\bperspective\b/i, "👓"],
    [/\breliable\b/i, "🔧"],
    [/\bchallenge\b/i, "🎯"],
    [/\bestimate\b/i, "📏"],
    [/\bsophisticated\b/i, "🎩"],
    [/\bnuance\b/i, "🎨"],
    [/\bresilient\b/i, "🌱"],
    [/\bambiguity\b/i, "❓"],
    [/\bconcise\b/i, "✂️"]
  ];

  var DEFAULT_EMOJI = "💡";
  var MISSING_EXAMPLE = "Sin oración de ejemplo para esta palabra.";

  function text(value) {
    return typeof value === "string" ? value.trim() : "";
  }

  function missingExampleRow() {
    return { sentence: MISSING_EXAMPLE, emoji: DEFAULT_EMOJI };
  }

  function emojiForSentence(sentence) {
    var source = text(sentence);
    for (var index = 0; index < EMOJI_BY_KEYWORD.length; index += 1) {
      if (EMOJI_BY_KEYWORD[index][0].test(source)) {
        return EMOJI_BY_KEYWORD[index][1];
      }
    }
    return DEFAULT_EMOJI;
  }

  function rowFromClue(clue) {
    if (!clue) {
      return null;
    }
    var example = text(clue.example);
    if (example) {
      return { sentence: example, emoji: emojiForSentence(example) };
    }
    var mapped = CONTEXT_BY_CLUE[text(clue.clue_text)];
    if (mapped) {
      return { sentence: mapped.sentence, emoji: mapped.emoji };
    }
    return missingExampleRow();
  }

  function rowFromEntry(entry) {
    if (!entry) {
      return null;
    }
    var example = text(entry.example);
    if (example) {
      return { sentence: example, emoji: emojiForSentence(example) };
    }
    var definition =
      text(entry.clue) ||
      text(entry.clue_text) ||
      text(entry.definition) ||
      text(entry.definition_en) ||
      text(entry.static_hint);
    var mapped = CONTEXT_BY_CLUE[definition];
    if (mapped) {
      return { sentence: mapped.sentence, emoji: mapped.emoji };
    }
    return missingExampleRow();
  }

  function rowsFromDetail(detail) {
    if (!detail) {
      return [];
    }
    if (Array.isArray(detail.entries) && detail.entries.length) {
      return detail.entries.map(rowFromEntry).filter(Boolean);
    }
    if (Array.isArray(detail.clues)) {
      return detail.clues.map(rowFromClue).filter(Boolean);
    }
    return [];
  }

  function rowsFromDom() {
    if (!document || typeof document.querySelectorAll !== "function") {
      return [];
    }
    var buttons = document.querySelectorAll(
      "[data-clue-list] [data-focus-clue]"
    );
    var rows = [];
    Array.prototype.forEach.call(buttons, function (button) {
      var label = button.querySelector("strong");
      var clueText = button.textContent || "";
      if (label && label.textContent) {
        clueText = clueText.slice(label.textContent.length);
      }
      var mapped = CONTEXT_BY_CLUE[text(clueText)];
      if (mapped) {
        rows.push({ sentence: mapped.sentence, emoji: mapped.emoji });
      } else {
        rows.push(missingExampleRow());
      }
    });
    return rows;
  }

  function panelElement() {
    return document.querySelector("[data-context-panel]");
  }

  function listElement() {
    return document.querySelector("[data-context-list]");
  }

  function statusElement() {
    return document.querySelector("[data-context-status]");
  }

  function setStatus(message) {
    var node = statusElement();
    if (node) {
      node.textContent = message;
    }
  }

  function renderRows(rows) {
    var target = listElement();
    if (!target) {
      return;
    }
    target.replaceChildren();
    if (!rows.length) {
      setStatus("El contexto aparecerá cuando cargues un minicrucigrama.");
      return;
    }
    rows.forEach(function (row) {
      var item = document.createElement("li");
      item.className = "cw-context__item";

      var sentence = document.createElement("p");
      sentence.className = "cw-context__sentence";
      sentence.appendChild(document.createTextNode(row.sentence + " "));

      var emoji = document.createElement("span");
      emoji.className = "cw-context__emoji";
      emoji.setAttribute("aria-hidden", "true");
      emoji.textContent = row.emoji;
      sentence.appendChild(emoji);

      item.appendChild(sentence);
      target.appendChild(item);
    });
    setStatus("");
  }

  function render(detail) {
    renderRows(rowsFromDetail(detail));
    toggle(false);
  }

  function renderInitial() {
    toggle(false);
    var target = listElement();
    if (!target || target.children.length) {
      return;
    }
    renderRows(rowsFromDom());
  }

  function toggle(force) {
    var node = panelElement();
    if (!node) {
      return;
    }
    var button = document.querySelector("[data-context-toggle]");
    var expand = typeof force === "boolean" ? force : node.hidden;
    node.hidden = !expand;
    if (button) {
      button.setAttribute("aria-expanded", String(expand));
      button.classList.toggle("is-open", expand);
    }
  }

  function wire() {
    var button = document.querySelector("[data-context-toggle]");
    if (button) {
      button.addEventListener("click", function () {
        toggle();
      });
    }
  }

  window.CruciWordContext = {
    render: render,
    renderInitial: renderInitial,
    toggle: toggle
  };

  wire();
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", renderInitial);
  } else {
    renderInitial();
  }
}());
