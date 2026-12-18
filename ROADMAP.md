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

**Phase 1: refresh efficiency** *(done; tested with a fake display, not yet on the Pi)*
1. **Skip unchanged refresh.** Hash the final rotated image in `_push()` and skip `display.show()` when it matches the last one. Button presses and orientation or mode changes always force a refresh. Two things would stop it working:
   - The paper texture uses random noise, so every render differs. Make it deterministic.
   - The dashboard's "Updated HH:MM" text changes on every refresh. Drop it or exclude it from the hash.
   - *Done.* The texture now uses a fixed seed and the dashboard no longer shows an update time. A skipped refresh doesn't change "Last refresh" on the Status screen.
2. **Next-change hints** *(needs step 1).* Replace the fixed refresh times with per-mode hints, using the existing times as a ceiling. The calendar hint is the next event start or end. Now-playing polls fast only while playing. Weather is hourly and the dashboard stays fixed.
   - *Done in `hints.py`, with one change.* The calendar screen has nothing that changes when an event starts, so its hint is midnight (today's header moves). Weather checks on the hour, and now-playing checks every 30 seconds while music is playing. Hints can only bring a check forward, and unchanged screens cost no panel refresh.
3. **Quiet hours.** `QUIET_HOURS` in config (start, end, may wrap midnight, optional weekdays). Automatic refreshes skip it and buttons bypass it. Consider one final refresh when the window starts.
   - *Done.* At the start of the window an info screen is replaced by your photo mode. The timer run in `main.py` also respects it.

**Phase 2: info screens as peeks** *(done; tested with a fake display)*
- After 30 minutes without a button press, weather, calendar, heating and now-playing return to your last photo mode. Status times out sooner, about 5 minutes. Recipe is exempt.

**Phase 3: Immich improvements** *(done, tested against a fake Immich server; not yet against yours)*
1. A weighted pool: favourites, on-this-day and a shared "Frame" album, with a memory of recent photos so there are no repeats. Optionally prefer photos matching the frame's orientation.
2. A rolling cache of about 50 images with background prefetch and offline fallback, instead of one cached file.
3. For sending photos from your phone, you just add them to the Frame album in the Immich app, with no extra code.
4. *Not done:* background prefetch (a fetch takes seconds against a ~30 second panel refresh) and the orientation preference. The API key now also needs the `album.read` permission.

**Immich corner label** *(planned, not started)*
- Immich photos already show a small bottom-right label with the capture date, such as "9 Dec 2019". The wording would depend on how the photo was chosen:
  - On-this-day photos show "On this day 2024" (the year it was taken).
  - Favourites, Frame album and random photos show "1st Dec 2025" (day with ordinal, short month, year).
- Changes:
  - `_choose()` in `immich.py` returns the source it picked from. The fallback random pick is labelled "random".
  - `fetch_new()` stores that source with each cached photo, so an offline cached photo keeps its label. Older cache entries without a source show the plain date.
  - `photo_date()` is replaced by `photo_label()`, with a small ordinal helper for 1st, 2nd, 3rd, 11th–13th, 21st, 22nd, 23rd and 31st.
  - `render_immich` in `main.py` calls `photo_label()`. It's the only caller.
- Decisions:
  - It uses Immich's local capture date, so there's no time-zone off-by-one.
  - The label reflects how the photo was chosen this time.
  - Local-folder photos are unchanged.
  - A location lookup, if enabled, still appears before the label.
- Open choice: "On this day 2024" as written, or "On this day · 5 years ago".
- Verification: test with the fake Immich server for each source, the ordinal cases, an offline cached photo, and an old cache entry without a source. The earlier Phase 1–3 tests must still pass, with the `photo_date` check updated.

**Phase 4: Spectra dithering** *(independent, needs the real panel)*
- Quantise to the 6-colour palette with Floyd–Steinberg, add a `DITHER` setting, then retune or drop the warmth boost. Compare against `preview.py` renders.
- What the `inky` library does (read from its 2.8.0 source; check the version on the Pi): `set_image(image, saturation=0.5)` on the 7.3" Spectra 6 display (`inky_e673`) quantises any RGB image with Floyd–Steinberg against a blend of ideal and measured palette colours. The `saturation` argument sets that blend. A palette-mode image with exactly six colours is mapped with no dithering at all, so we can dither the photo ourselves and hand it over pre-quantised.
- The class chosen by `inky.auto` depends on the board's EEPROM, so confirm on the Pi that it is `inky_e673`.

**Phase 4b: crisp info screens** *(done; checked with the simulation, not yet on the real panel)*
- `python preview.py <screen> --panel [--day | --night] [--no-texture]` approximates the panel. Its colour values are estimates, so it shows jaggedness and noise, not exact hues.
- The problem: flat colours outside the six panel colours (grey lines, teal and orange blocks, the charcoal night background) were dithered into speckle and dotted lines.
- What changed:
  - `panel.py` holds the six colours and `snap()`, which maps every pixel to the nearest one with no dithering.
  - The weather, calendar, heating and status screens, and the error screens, draw only in those colours. `_push(..., ui=True)` snaps them and calls `set_image(..., saturation=0.0)`, so the library's palette is exactly the colours drawn and nothing is dithered. A display without a `saturation` option still works.
  - The night background is pure black and the day background pure white. Secondary text is the same colour as the main text and differs by size. The paper texture is off on info screens.
  - Icons are drawn at their final size with outlines, so no blended edge pixels appear. The calendar grid is dotted, event blocks are solid blue, red, green or yellow with an outline, and the heating icons use blue (yellow at night) or red when heating.
  - Photos and the now-playing artwork are untouched and keep the library's dithering.
- Still to check on the panel: small-text legibility and the real colours.

**Demo mode** *(done; tested with a fake display, not yet on the Pi)*
- Hold B to start a demo that cycles through the screens in `DEMO_MODES`: photo, Immich, artwork, heating, now playing, weather, calendar and status. Each screen stays for `DEMO_SECONDS` after its panel refresh finishes, and the whole demo stops after `DEMO_DURATION_SECONDS`.
- Any button press stops it and puts back the screen you were on. The press only stops the demo, it doesn't also do its normal action. Holding B again also stops it.
- Image modes show a new photo each pass, and the corner badge reads "Demo · <screen>". A demo is not interrupted by the info-screen timeout or quiet hours. If the service restarts mid-demo, it restores the earlier screen on start.
- Short pressing B now acts when you release it, because the button also has a hold action.
- It refreshes the panel about once a minute, much faster than the recommended 180 seconds, so keep demos short.

**Button guide on the Status screen** *(planned, not started; a mock-up exists)*
- The buttons are hard to read on the physical frame, so the Status screen would show a small guide lined up with them: a pointer, the letter in a circle, the function in bold, and a smaller line below.
- Layout follows the current orientation:
  - Portrait: along the top edge, left to right D, C, B, A.
  - Landscape: down the left edge, top to bottom A, B, C, D, in a narrow strip of about 112 pixels with a divider before the Status columns. The title and second line sit below each button's circle, using the vertical space between the buttons.
- Text lines:
  - A: "Next photo" / "or refresh"
  - B: "Auto-advance" / "hold: Demo"
  - C: "Rotate" / "now: Portrait" (the current orientation)
  - D: "Next mode" / "hold: Status"
- Labels should be small: letters in a circle about 24 pixels across, titles about 11 pixels bold, and the second line about 9–10 pixels. Check legibility on the real panel and raise the sizes if needed.
- The landscape strip still narrows the Status columns a little, so shorten the values that truncate (disk, current track), or drop the IP line.
- Open questions: confirm the portrait buttons are along the top edge, measure where each button sits so the labels line up (probably a small setting for the positions), and decide whether the second line for B should show the live state ("Auto: Off") instead of the hold action.
- The mock-up images are in `%TEMP%\inkyframe_preview` (`buttons_mockup_portrait_panel.png` and `buttons_mockup_landscape_panel.png`), outside the repo.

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