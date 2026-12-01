(function (root, factory) {
  "use strict";

  var api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.CruciAchievementCalculator = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var CONFIG = Object.freeze({
    basePoints: 100,
    hintPenalty: 5,
    floorPoints: 70
  });

  function objectOrEmpty(value) {
    return value && typeof value === "object" && !Array.isArray(value) ? value : {};
  }

  function nonnegativeInteger(value, fallback) {
    var number = Number(value);
    if (!isFinite(number) || number < 0) {
      return fallback;
    }
    return Math.floor(number);
  }

  function cleanWord(value) {
    return String(value || "")
      .trim()
      .toUpperCase();
  }

  function wordScore(hintsUsed, config) {
    var hints = nonnegativeInteger(hintsUsed, 0);
    return Math.max(config.floorPoints, config.basePoints - config.hintPenalty * hints);
  }

  function messageFor(ratio) {
    if (ratio >= 0.9) {
      return "¡Qué trabajo tan bonito! Estas palabras ya están contigo.";
    }
    if (ratio >= 0.6) {
      return "Vas muy bien: cada repaso hace que estas palabras se queden.";
    }
    return "Cada intento cuenta. Hoy ya diste un paso importante.";
  }

  function calculate(input, options) {
    var data = objectOrEmpty(input);
    var config = Object.assign({}, CONFIG, objectOrEmpty(options));
    var correctWords = Array.isArray(data.correctWords) ? data.correctWords : [];
    var answers = objectOrEmpty(data.answers);
    var hintsByWord = objectOrEmpty(data.hintsByWord);
    var words = [];

    correctWords.forEach(function (clueKey) {
      var word = cleanWord(answers[clueKey]);
      if (!word) {
        return;
      }
      var hints = nonnegativeInteger(hintsByWord[clueKey], 0);
      words.push({
        clueKey: String(clueKey),
        word: word,
        hintsUsed: hints,
        points: wordScore(hints, config)
      });
    });

    var totalPoints = words.reduce(function (sum, item) {
      return sum + item.points;
    }, 0);
    var totalWords = nonnegativeInteger(data.totalWords, words.length);
    var ratio = totalWords > 0 ? words.length / totalWords : 0;

    return {
      totalPoints: totalPoints,
      correctWords: words.length,
      totalWords: totalWords,
      words: words,
      message: messageFor(ratio)
    };
  }

  function create(options) {
    var config = Object.assign({}, CONFIG, objectOrEmpty(options));
    return {
      calculate: function (input) {
        return calculate(input, config);
      },
      wordScore: function (hintsUsed) {
        return wordScore(hintsUsed, config);
      }
    };
  }

  return {
    CONFIG: CONFIG,
    calculate: calculate,
    wordScore: function (hintsUsed) {
      return wordScore(hintsUsed, CONFIG);
    },
    messageFor: messageFor,
    create: create
  };
});
