(function (root, factory) {
  "use strict";

  var api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.CruciAmbientAudio = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  var MASTER_LEVEL = 0.12;
  var MIN_GAIN = 0.0001;
  var CLICK = Object.freeze({
    frequency: 190,
    duration: 0.14,
    peak: 0.045,
    attack: 0.012,
    decay: 0.03,
    release: 0.05,
    type: "triangle"
  });
  var CHORD = Object.freeze({
    frequencies: Object.freeze([220, 277.18, 329.63]),
    spacing: 0.07,
    duration: 0.42,
    peak: 0.035,
    attack: 0.03,
    decay: 0.1,
    release: 0.1,
    type: "sine"
  });

  function host(target) {
    if (target && target.window) {
      return target.window;
    }
    return target || {};
  }

  function storage(target) {
    if (target && target.storage) {
      return target.storage;
    }
    var current = host(target);
    return current && current.CruciStorage ? current.CruciStorage : null;
  }

  function readMuted(target) {
    var store = storage(target);
    if (!store || typeof store.getAmbientMuted !== "function") {
      return true;
    }
    try {
      return store.getAmbientMuted() === true;
    } catch (error) {
      return true;
    }
  }

  function writeMuted(target, muted) {
    var store = storage(target);
    if (!store || typeof store.setAmbientMuted !== "function") {
      return false;
    }
    try {
      return store.setAmbientMuted(muted === true) !== false;
    } catch (error) {
      return false;
    }
  }

  function contextConstructor(target) {
    var current = host(target);
    if (!current) {
      return null;
    }
    return current.AudioContext || current.webkitAudioContext || null;
  }

  function isSupported(target) {
    return typeof contextConstructor(target) === "function";
  }

  function buildApi(target) {
    var state = {
      context: null,
      master: null,
      muted: readMuted(target)
    };

    function ensureContext() {
      if (state.context) {
        return state.context;
      }
      var Constructor = contextConstructor(target);
      if (typeof Constructor !== "function") {
        return null;
      }
      try {
        state.context = new Constructor();
        state.master = state.context.createGain();
        state.master.gain.value = state.muted ? 0 : MASTER_LEVEL;
        if (typeof state.master.connect === "function") {
          state.master.connect(state.context.destination);
        }
        return state.context;
      } catch (error) {
        state.context = null;
        state.master = null;
        return null;
      }
    }

    function resume(context) {
      try {
        if (context.state === "suspended" && typeof context.resume === "function") {
          var pending = context.resume();
          if (pending && typeof pending.catch === "function") {
            pending.catch(function () {});
          }
        }
      } catch (error) {
        return;
      }
    }

    function activeContext() {
      if (state.muted) {
        return null;
      }
      var context = ensureContext();
      if (!context) {
        return null;
      }
      resume(context);
      return context;
    }

    function rampMaster() {
      if (!state.context || !state.master || !state.master.gain) {
        return;
      }
      var gain = state.master.gain;
      var now = state.context.currentTime || 0;
      try {
        if (typeof gain.cancelScheduledValues === "function") {
          gain.cancelScheduledValues(now);
        }
        if (typeof gain.setValueAtTime === "function") {
          gain.setValueAtTime(typeof gain.value === "number" ? gain.value : 0, now);
        }
        if (typeof gain.linearRampToValueAtTime === "function") {
          gain.linearRampToValueAtTime(state.muted ? 0 : MASTER_LEVEL, now + 0.05);
        }
      } catch (error) {
        return;
      }
    }

    function scheduleTone(context, start, options) {
      var oscillator = context.createOscillator();
      var gain = context.createGain();
      var attackEnd = start + options.attack;
      var releaseStart = start + options.duration - options.release;
      var decayEnd = Math.min(attackEnd + options.decay, releaseStart);
      var sustain = options.peak * 0.7;

      oscillator.type = options.type;
      oscillator.frequency.value = options.frequency;
      gain.gain.setValueAtTime(MIN_GAIN, start);
      gain.gain.linearRampToValueAtTime(options.peak, attackEnd);
      gain.gain.linearRampToValueAtTime(sustain, decayEnd);
      gain.gain.setValueAtTime(sustain, releaseStart);
      gain.gain.exponentialRampToValueAtTime(MIN_GAIN, start + options.duration);

      if (typeof oscillator.connect === "function") {
        oscillator.connect(gain);
      }
      if (typeof gain.connect === "function") {
        gain.connect(state.master);
      }
      oscillator.start(start);
      oscillator.stop(start + options.duration + 0.01);
    }

    function playClueClick() {
      var context = activeContext();
      if (!context) {
        return false;
      }
      try {
        scheduleTone(context, context.currentTime || 0, CLICK);
        return true;
      } catch (error) {
        return false;
      }
    }

    function playCompletion() {
      var context = activeContext();
      if (!context) {
        return false;
      }
      try {
        CHORD.frequencies.forEach(function (frequency, index) {
          scheduleTone(context, (context.currentTime || 0) + index * CHORD.spacing, {
            frequency: frequency,
            duration: CHORD.duration,
            peak: CHORD.peak,
            attack: CHORD.attack,
            decay: CHORD.decay,
            release: CHORD.release,
            type: CHORD.type
          });
        });
        return true;
      } catch (error) {
        return false;
      }
    }

    function setMuted(muted) {
      state.muted = muted === true;
      writeMuted(target, state.muted);
      rampMaster();
      return state.muted;
    }

    function sync() {
      state.muted = readMuted(target);
      rampMaster();
      return state.muted;
    }

    return {
      isSupported: function () {
        return isSupported(target);
      },
      isMuted: function () {
        return state.muted;
      },
      setMuted: setMuted,
      sync: sync,
      unlock: function () {
        if (state.muted) {
          return false;
        }
        var context = ensureContext();
        if (!context) {
          return false;
        }
        resume(context);
        return true;
      },
      playClueClick: playClueClick,
      playCompletion: playCompletion,
      create: buildApi
    };
  }

  return buildApi(root);
});
