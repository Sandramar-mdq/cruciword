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
  var FALLBACK_DELAY_MS = 400;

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

  function readVoices(synth) {
    if (!synth || typeof synth.getVoices !== "function") {
      return [];
    }
    try {
      var voices = synth.getVoices();
      if (Array.isArray(voices)) {
        return voices;
      }
      if (voices && typeof voices.length === "number") {
        return Array.prototype.slice.call(voices);
      }
      return [];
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

  function matchesEnglish(voice) {
    return (
      !!voice &&
      typeof voice.lang === "string" &&
      /^en(?:[-_]|$)/i.test(voice.lang)
    );
  }

  function createState() {
    return {
      voices: null,
      listening: false,
      pending: null,
      timer: null,
      generation: 0
    };
  }

  function timerApi() {
    var setTimeoutFunction =
      typeof setTimeout === "function" ? setTimeout : null;
    var clearTimeoutFunction =
      typeof clearTimeout === "function" ? clearTimeout : null;
    return {
      set: setTimeoutFunction,
      clear: clearTimeoutFunction
    };
  }

  function clearPending(state) {
    var timers = timerApi();
    if (state.timer !== null && timers.clear) {
      timers.clear(state.timer);
    }
    state.timer = null;
    state.pending = null;
  }

  function listenForVoices(synth, refresh) {
    if (typeof synth.addEventListener === "function") {
      try {
        synth.addEventListener("voiceschanged", refresh);
        return true;
      } catch (error) {
        return false;
      }
    }
    try {
      var previous = synth.onvoiceschanged;
      synth.onvoiceschanged = function (event) {
        refresh();
        if (typeof previous === "function") {
          previous.call(synth, event);
        }
      };
      return true;
    } catch (error) {
      return false;
    }
  }

  function startSpeech(text, settings, target, state, language) {
    try {
      var synth = synthesis(target);
      var Constructor = utteranceConstructor(target);
      if (!synth || !Constructor) {
        return false;
      }

      var utterance = new Constructor(text);
      var voice = getVoice(target, language, state);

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

      synth.speak(utterance);
      return true;
    } catch (error) {
      if (typeof settings.onError === "function") {
        try {
          settings.onError(error);
        } catch (callbackError) {
          return false;
        }
      }
      return false;
    }
  }

  function ensureVoiceListener(target, state) {
    if (state.listening) {
      return;
    }
    var synth = synthesis(target);
    if (!synth) {
      return;
    }

    state.listening = listenForVoices(synth, function () {
      state.voices = readVoices(synth);
      if (!state.pending) {
        return;
      }

      var pending = state.pending;
      if (pending.generation !== state.generation) {
        state.pending = null;
        return;
      }

      clearPending(state);
      startSpeech(
        pending.text,
        pending.settings,
        target,
        state,
        pending.language
      );
    });
  }

  function voicesFor(target, state) {
    var synth = synthesis(target);
    if (!synth) {
      return [];
    }
    ensureVoiceListener(target, state);
    if (!state.voices || state.voices.length === 0) {
      state.voices = readVoices(synth);
    }
    return state.voices;
  }

  function getVoice(target, preferredLanguage, state) {
    var preferred =
      preferredLanguage === LANGUAGES[1] ? LANGUAGES[1] : LANGUAGES[0];
    var order =
      preferred === LANGUAGES[1]
        ? [LANGUAGES[1], LANGUAGES[0]]
        : [LANGUAGES[0], LANGUAGES[1]];
    var voices = voicesFor(target, state);

    for (var priority = 0; priority < order.length; priority += 1) {
      for (var index = 0; index < voices.length; index += 1) {
        if (matchesLanguage(voices[index], order[priority])) {
          return voices[index];
        }
      }
    }

    for (var englishIndex = 0; englishIndex < voices.length; englishIndex += 1) {
      if (matchesEnglish(voices[englishIndex])) {
        return voices[englishIndex];
      }
    }

    return voices[0] || null;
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

  function speak(text, options, target, state) {
    var settings = options || {};
    if (!isSupported(target)) {
      return false;
    }

    var value = text === null || text === undefined ? "" : String(text).trim();
    if (!value) {
      return false;
    }

    var synth = synthesis(target);
    var language =
      settings.lang === LANGUAGES[1] ? LANGUAGES[1] : LANGUAGES[0];

    try {
      state.generation += 1;
      var generation = state.generation;
      clearPending(state);
      synth.cancel();
    } catch (error) {
      return false;
    }

    var voices = voicesFor(target, state);
    if (voices.length) {
      return startSpeech(value, settings, target, state, language);
    }

    state.pending = {
      text: value,
      settings: settings,
      language: language,
      generation: generation
    };

    var timers = timerApi();
    if (!timers.set) {
      return true;
    }

    state.timer = timers.set(function () {
      if (!state.pending || state.pending.generation !== generation) {
        return;
      }
      var pending = state.pending;
      clearPending(state);
      startSpeech(
        pending.text,
        pending.settings,
        target,
        state,
        pending.language
      );
    }, FALLBACK_DELAY_MS);

    return true;
  }

  function stop(target, state) {
    try {
      state.generation += 1;
      clearPending(state);
      var synth = synthesis(target);
      if (synth && typeof synth.cancel === "function") {
        synth.cancel();
      }
    } catch (error) {
      return;
    }
  }

  function apiFor(target) {
    var state = createState();
    return {
      RATES: RATES,
      LANGUAGES: LANGUAGES,
      isSupported: function () {
        return isSupported(target);
      },
      getVoice: function (language) {
        return getVoice(target, language, state);
      },
      speak: function (text, options) {
        return speak(text, options, target, state);
      },
      stop: function () {
        stop(target, state);
      },
      create: apiFor
    };
  }

  return apiFor(root);
});
