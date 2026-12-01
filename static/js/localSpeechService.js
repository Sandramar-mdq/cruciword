(function (root, factory) {
  "use strict";

  var api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.CruciLocalSpeech = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  var RATES = Object.freeze({ normal: 0.85, slow: 0.65 });
  var LANGUAGES = Object.freeze(["en-US", "en-GB"]);

  function host(target) {
    if (target && target.window) {
      return target.window;
    }
    return target || {};
  }

  function synthesis(target) {
    var current = host(target);
    return current && current.speechSynthesis ? current.speechSynthesis : null;
  }

  function utteranceConstructor(target) {
    var current = host(target);
    return current && typeof current.SpeechSynthesisUtterance === "function"
      ? current.SpeechSynthesisUtterance
      : null;
  }

  function isSupported(target) {
    var synth = synthesis(target);
    var Constructor = utteranceConstructor(target);
    return !!(
      synth &&
      Constructor &&
      typeof synth.speak === "function" &&
      typeof synth.cancel === "function"
    );
  }

  function getVoices(target) {
    var synth = synthesis(target);
    if (!synth || typeof synth.getVoices !== "function") {
      return [];
    }
    try {
      var voices = synth.getVoices();
      return Array.isArray(voices) ? voices : [];
    } catch (error) {
      return [];
    }
  }

  function matchesLanguage(voice, language) {
    return (
      !!voice &&
      typeof voice.lang === "string" &&
      voice.lang.toLowerCase() === language.toLowerCase()
    );
  }

  function getVoice(target, preferredLanguage) {
    var preferred =
      preferredLanguage === LANGUAGES[1] ? LANGUAGES[1] : LANGUAGES[0];
    var order =
      preferred === LANGUAGES[1]
        ? [LANGUAGES[1], LANGUAGES[0]]
        : [LANGUAGES[0], LANGUAGES[1]];
    var voices = getVoices(target);

    for (var priority = 0; priority < order.length; priority += 1) {
      for (var index = 0; index < voices.length; index += 1) {
        if (matchesLanguage(voices[index], order[priority])) {
          return voices[index];
        }
      }
    }
    return null;
  }

  function resolveRate(rate) {
    if (rate === "slow") {
      return RATES.slow;
    }
    if (rate === "normal") {
      return RATES.normal;
    }
    if (typeof rate === "number" && isFinite(rate) && rate > 0) {
      return rate;
    }
    return RATES.normal;
  }

  function speak(text, options, target) {
    var settings = options || {};
    if (!isSupported(target)) {
      return false;
    }

    var value = text === null || text === undefined ? "" : String(text).trim();
    if (!value) {
      return false;
    }

    try {
      var synth = synthesis(target);
      var Constructor = utteranceConstructor(target);
      var utterance = new Constructor(value);
      var language =
        settings.lang === LANGUAGES[1] ? LANGUAGES[1] : LANGUAGES[0];
      var voice = getVoice(target, language);

      utterance.lang = language;
      if (voice) {
        utterance.voice = voice;
      }
      utterance.rate = resolveRate(settings.rate);
      if (typeof settings.onStart === "function") {
        utterance.onstart = settings.onStart;
      }
      if (typeof settings.onEnd === "function") {
        utterance.onend = settings.onEnd;
      }
      if (typeof settings.onError === "function") {
        utterance.onerror = settings.onError;
      }

      synth.cancel();
      synth.speak(utterance);
      return true;
    } catch (error) {
      return false;
    }
  }

  function stop(target) {
    try {
      var synth = synthesis(target);
      if (synth && typeof synth.cancel === "function") {
        synth.cancel();
      }
    } catch (error) {
      return;
    }
  }

  function apiFor(target) {
    return {
      RATES: RATES,
      LANGUAGES: LANGUAGES,
      isSupported: function () {
        return isSupported(target);
      },
      getVoice: function (language) {
        return getVoice(target, language);
      },
      speak: function (text, options) {
        return speak(text, options, target);
      },
      stop: function () {
        stop(target);
      },
      create: apiFor
    };
  }

  return apiFor(root);
});
