## Plan: photo-first roadmap for the frame

Everything from the "bonus screens" discussion and your other thread, in one order. The principle is that this is a photo frame first, so the work is mostly about the photo pipeline, refresh efficiency and control. The only new screen is the recipe one.

**Your decisions so far**
- Recipes come from pasted URLs.
- HA control uses REST endpoints.
- The photo, Immich and artwork modes stay separate.
- Info screens return to photos after 30 minutes.

**Phase 0: housekeeping (do first)**
1. Review and commit the existing uncommitted work in logical commits: the EXIF, face and location changes from the other thread, plus the controller, forecast, status, weather, calendar and dashboard work from this one.
2. After you confirm, delete the dead code: `clockface.py`, `weather.py`, `SHOW_WEATHER`, and the OpenWeatherMap key setting. `quotes.py` stays.

**Phase 1: refresh efficiency** (in this order)
1. **Skip unchanged refresh.** Hash the final rotated image in `_push()` and skip `display.show()` when it matches the last one. Button presses and orientation or mode changes always force a refresh. Two things would stop it working:
   - The paper texture uses random noise, so every render differs. Make it deterministic.
   - The dashboard's "Updated HH:MM" text changes on every refresh. Drop it or exclude it from the hash.
2. **Next-change hints** *(needs step 1).* Replace the fixed refresh times with per-mode hints, using the existing times as a ceiling. The calendar hint is the next event start or end. Now-playing polls fast only while playing. Weather is hourly and the dashboard stays fixed.
3. **Quiet hours.** `QUIET_HOURS` in config (start, end, may wrap midnight, optional weekdays). Automatic refreshes skip it and buttons bypass it. Consider one final refresh when the window starts.

**Phase 2: info screens as peeks** *(needs Phase 1 scheduler)*
- After 30 minutes without a button press, weather, calendar, heating and now-playing return to your last photo mode. Status times out sooner, about 5 minutes. Recipe is exempt.

**Phase 3: Immich improvements** *(inside the existing Immich mode)*
1. A weighted pool: favourites, on-this-day and a shared "Frame" album, with a memory of recent photos so there are no repeats. Optionally prefer photos matching the frame's orientation.
2. A rolling cache of about 50 images with background prefetch and offline fallback, instead of one cached file.
3. For sending photos from your phone, you just add them to the Frame album in the Immich app, with no extra code.

**Phase 4: Spectra dithering** *(independent, needs the real panel)*
- Quantise to the 6-colour palette with Floyd–Steinberg, add a `DITHER` setting, then retune or drop the warmth boost. Compare against `preview.py` renders.

**Phase 5: Home Assistant control and settings**
- A small built-in HTTP server in the button service, with a token (the API stays off if none is set). Endpoints are `/status`, `/next`, `/refresh`, `/mode/<name>`, `/orientation`, `/auto-advance`, `/recipe and /settings`.
- Example HA YAML (`rest_command`, a REST sensor) goes in the module docstring. It's LAN-only.
- Runtime settings overlay. A new settings.py keeps a JSON file, like the orientation file, that overrides an allow-list of settings:
   - auto-advance on/off and interval
   - quiet hours
   - info-screen timeout
   - status badge
   - calendar weekends
   - Immich weights
   - mode order
- Values are validated by type and range and apply without a restart. Secrets, URLs, GPIO pins, entity IDs and paths stay in config.py and the env file, and are never editable through the API.
- GET `/settings` and PUT `/settings` are in the same token-protected API. The effective values are shown on the Status screen.
- In HA, expose only the few settings you'd change often (auto-advance, a quiet-hours switch, the info timeout) as switches or numbers.

**Phase 6: recipe mode** *(needs Phases 2 and 5)*
1. `recipe.py` fetches the pasted URL, reads the page's structured recipe data, and saves it locally.
2. `recipeview.py` shows ingredients and method on one screen, shrinking text to fit, with extra pages only if it overflows. Landscape uses two columns and portrait stacks them.
3. In recipe mode A is next page, B is previous page and D exits. It's reached through the API, not the mode cycle. You'd send the URL from HA or a phone shortcut.

**Not in this plan:** a web upload page, a generated settings admin page (the /settings API is built so one can be added later), MQTT, Mealie or Tandoor support, message and alert screens, and per-step recipe refreshes (too slow at about 30 seconds per refresh).

**Relevant files:** `main.py`, `controller.py`, `frame_state.py`, `immich.py`, `layouts.py`, `dashboard.py`, `config.py`, `buttons.py`, `status.py`, `preview.py`. New files: `api.py`, `recipe.py`, `recipeview.py`, `settings.py`.

**Verification**
- Test with a throwaway Python venv outside the repo, using a fake display. Cover coalescing, the info timeout, quiet hours, refresh hints, API auth, and recipe parsing against saved sample pages.
- Check new screens with `preview.py`.
- Only the Pi can test the dithering, GPIO and real HA calls.

**Further considerations**
1. **Order:** I'd do Phases 0, 1 and 3 first, since they improve the core photo experience. Phases 5 and 6 come after that.
2. **Tests:** I'd commit the fake-display tests to a `tests/` folder, since the logic is growing. Is that OK, or should they stay outside the repo?