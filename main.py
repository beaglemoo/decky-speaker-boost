import os
import json
import math
import time
import asyncio
import subprocess

import decky

# Files / node names this plugin owns
PW_CONF_DIR = os.path.join(decky.DECKY_USER_HOME, ".config", "pipewire", "pipewire.conf.d")
PW_CONF = os.path.join(PW_CONF_DIR, "99-speaker-boost.conf")
SINK_NODE = "effect_input.boost"      # the boosted sink apps/Steam play to
OUT_NODE = "effect_output.boost"      # filter output -> hardware
GAIN_CTRL = "boost:Gain"              # <graph node>:<control>

MIN_PCT = 100
MAX_PCT = 200
DEFAULT_PCT = 200


def pct_to_db(pct):
    pct = max(MIN_PCT, min(MAX_PCT, int(pct)))
    return 20.0 * math.log10(pct / 100.0) if pct > 0 else 0.0


CONFIG_TEMPLATE = '''# Managed by the Speaker Boost Decky plugin. Removed on uninstall.
context.modules = [
    {   name = libpipewire-module-filter-chain
        args = {
            node.description = "Speakers (Boosted)"
            media.name       = "Speakers (Boosted)"
            filter.graph = {
                nodes = [
                    { type = builtin  name = boost  label = bq_highshelf
                      control = { "Freq" = 10.0  "Q" = 0.707  "Gain" = %(db).2f } }
                ]
            }
            capture.props = {
                node.name        = "effect_input.boost"
                media.class      = Audio/Sink
                node.description = "Speakers (Boosted)"
                audio.channels   = 2
                audio.position   = [ FL FR ]
            }
            playback.props = {
                node.name        = "effect_output.boost"
                node.passive     = true
                node.target      = "%(hw)s"
                audio.channels   = 2
                audio.position   = [ FL FR ]
            }
        }
    }
]
'''


class Plugin:
    target = DEFAULT_PCT

    # --- shell helpers (backend runs as the deck user) -----------------------
    def _env(self):
        env = dict(os.environ)
        uid = os.getuid()
        env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{uid}")
        env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{uid}/bus")
        return env

    def _run(self, args, timeout=8):
        try:
            return subprocess.run(args, env=self._env(), capture_output=True,
                                  text=True, timeout=timeout)
        except Exception as e:
            decky.logger.error(f"run {args[:2]} failed: {e}")
            return None

    def _dump(self):
        r = self._run(["pw-dump"])
        if r and r.returncode == 0:
            try:
                return json.loads(r.stdout)
            except Exception:
                pass
        return []

    def _node_id(self, name):
        if not name:
            return None
        for o in self._dump():
            if o.get("type") != "PipeWire:Interface:Node":
                continue
            if o.get("info", {}).get("props", {}).get("node.name") == name:
                return o["id"]
        return None

    def _detect_hw_sink(self):
        # the real analogue speaker sink: an alsa_output.* that is not our filter
        fallback = None
        for o in self._dump():
            if o.get("type") != "PipeWire:Interface:Node":
                continue
            p = o.get("info", {}).get("props", {})
            n = p.get("node.name", "")
            if p.get("media.class") == "Audio/Sink" and n.startswith("alsa_output.") and "effect" not in n:
                if "analog" in n:
                    return n
                fallback = fallback or n
        return fallback

    def _restart_audio(self):
        for svc in ("pipewire", "pipewire-pulse", "wireplumber"):
            self._run(["systemctl", "--user", "restart", svc])
        time.sleep(4)

    def _set_gain(self, pct):
        nid = self._node_id(SINK_NODE)
        if nid is None:
            return False
        db = pct_to_db(pct)
        arg = '{ params = [ "%s" %.4f ] }' % (GAIN_CTRL, db)
        r = self._run(["pw-cli", "set-param", str(nid), "Props", arg])
        return r is not None and r.returncode == 0

    # --- settings ------------------------------------------------------------
    def _settings_path(self):
        return os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "settings.json")

    def _save(self):
        try:
            os.makedirs(decky.DECKY_PLUGIN_SETTINGS_DIR, exist_ok=True)
            with open(self._settings_path(), "w") as f:
                json.dump({"target": self.target}, f)
        except Exception as e:
            decky.logger.error(f"save failed: {e}")

    def _load(self):
        try:
            with open(self._settings_path()) as f:
                self.target = int(json.load(f).get("target", DEFAULT_PCT))
        except Exception:
            self.target = DEFAULT_PCT

    # --- setup / teardown ----------------------------------------------------
    def _ensure_setup(self):
        created = False
        if not os.path.exists(PW_CONF):
            hw = self._detect_hw_sink()
            if not hw:
                decky.logger.error("no hardware sink detected; cannot install boost")
                return
            os.makedirs(PW_CONF_DIR, exist_ok=True)
            with open(PW_CONF, "w") as f:
                f.write(CONFIG_TEMPLATE % {"db": pct_to_db(self.target), "hw": hw})
            decky.logger.info(f"wrote boost config targeting {hw}")
            self._restart_audio()
            created = True
        if self._node_id(SINK_NODE) is None:
            self._restart_audio()
            created = True
        bid = self._node_id(SINK_NODE)
        if bid is None:
            decky.logger.error("boost sink failed to load")
            return
        if created:
            # hardware at 100% (gain lives in the filter); make the boost sink default
            hwid = self._node_id(self._detect_hw_sink())
            if hwid:
                self._run(["wpctl", "set-volume", str(hwid), "1.0"])
            self._run(["wpctl", "set-default", str(bid)])
        self._set_gain(self.target)

    # --- API (frontend) ------------------------------------------------------
    async def set_boost(self, percent: int) -> bool:
        self.target = max(MIN_PCT, min(MAX_PCT, int(percent)))
        self._save()
        ok = self._set_gain(self.target)
        decky.logger.info(f"gain -> {self.target}% ({'ok' if ok else 'FAIL'})")
        return ok

    async def get_target(self) -> int:
        return self.target

    # --- lifecycle -----------------------------------------------------------
    async def _main(self):
        self.loop = asyncio.get_event_loop()
        self._load()
        self._ensure_setup()
        decky.logger.info(f"Speaker Boost ready at {self.target}%")

    async def _unload(self):
        decky.logger.info("Speaker Boost unloading")

    async def _uninstall(self):
        # remove our config and restore normal audio
        try:
            if os.path.exists(PW_CONF):
                os.remove(PW_CONF)
                decky.logger.info("removed boost config")
        except Exception as e:
            decky.logger.error(f"remove config failed: {e}")
        hw = self._detect_hw_sink()
        self._restart_audio()
        hwid = self._node_id(hw)
        if hwid:
            self._run(["wpctl", "set-default", str(hwid)])
            self._run(["wpctl", "set-volume", str(hwid), "1.0"])
        decky.logger.info("Speaker Boost uninstalled; audio restored")
