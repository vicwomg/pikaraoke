/**
 * SPA (Single Page Application) Navigation System for Pikaraoke
 * Enables dynamic content loading without full page refreshes
 */

(function() {
    'use strict';

    // Configuration
    const config = {
        contentSelector: '.box',
        linkSelector: 'a[href]', // Intercept all links, not just navbar
        scrollBehavior: 'smooth'
    };

    /**
     * Highlight the nav bar item for a path. Every item's id is its first path
     * segment ("/browse/rock" -> "browse"), so a new page needs no change here.
     * Strips the reverse proxy base path first, so callers can pass a raw
     * location. Shared with base.html, which highlights on a full page load.
     * @param {string} path - Path without a query string
     */
    window.highlightNavItem = function (path) {
        const basePath = window.pikaraokeConfig.basePath;
        if (basePath && path.startsWith(basePath)) {
            path = path.substring(basePath.length) || '/';
        }
        const segment = path === '/' ? 'home' : path.split('/')[1];

        $('.navbar-item').removeClass('is-active');

        // Nav ids are plain words. A path segment that is not one belongs to no
        // nav item, and interpolated into a selector it would throw out of
        // querySelectorAll and abandon the rest of the caller.
        if (/^[\w-]+$/.test(segment)) {
            $('#' + segment).addClass('is-active');
        }
    };

    /**
     * Navigate to `url` by POST, so a cross-site link cannot fire the route.
     * A POST form action keeps its query string, so pass the href unchanged.
     */
    window.postNavigate = function (url) {
        const form = document.createElement('form');
        form.method = 'POST';
        form.action = url;
        document.body.appendChild(form);
        form.submit();
    };

    // State management
    let isNavigating = false;
    let currentPath = window.location.pathname + window.location.search;
    let loadedResources = new Set(); // Track loaded external resources
    let isInitialized = false; // Prevent multiple initializations

    // Page-scoped socket listeners, dropped on the next navigation. The SPA
    // re-runs each page's script, so a plain bind would stack duplicates.
    let pageSocketSubs = [];

    // Subscribe to a socket event for the current page only. base.html's
    // permanent handlers use window.socket.on instead.
    window.onPageSocket = function (event, handler) {
        window.socket.on(event, handler);
        pageSocketSubs.push([event, handler]);
        return handler;
    };

    // One source of truth for the now-playing indicator the home, queue and
    // history pages each draw: a song is playing when one is loaded and not paused.
    window.isNowPlaying = function (np) {
        return !!(np && np.now_playing && !np.is_paused);
    };

    // Reusable clickable text-prompt over #text-prompt-modal. Resolves a
    // $.Deferred with the trimmed input on save, rejects on cancel/Escape/
    // background. $.Deferred not a Promise: cancel is normal, and a rejected
    // Promise with no .catch() logs on every dismissal.
    window.promptForText = function (opts) {
        opts = opts || {};
        const d = $.Deferred();
        const $modal = $('#text-prompt-modal');
        if (!$modal.length) {
            // No dialog on this page (the chromeless splash renders none).
            return d.reject();
        }
        const $input = $('#text-prompt-input');
        const $ok = $('#text-prompt-ok');
        const $secondary = $('#text-prompt-secondary');
        // The password field is the identity dialog's; every other caller leaves
        // opts.password unset and the field hidden, so it never shows for them.
        const pw = opts.password || null;
        const $pwField = $('#text-prompt-password-field');
        const $pw = $('#text-prompt-password');
        const $pwError = $('#text-prompt-password-error');
        // The language picker is the identity dialog's profile-mode field.
        const language = opts.language || null;
        const $langField = $('#text-prompt-language-field');
        const $lang = $('#text-prompt-language');

        // A label plus, when the field is required, a red asterisk the modal's
        // footnote legend explains. Rebuilt each open so no star leaks between callers.
        function setLabel(selector, text, required) {
            const $label = $(selector).toggleClass('is-hidden', !text).empty();
            if (!text) { return; }
            $label.text(text);
            if (required) { $label.append(' ').append($('<sup class="has-text-danger">*</sup>')); }
        }

        $('#text-prompt-title').text(opts.title || '');
        $('#text-prompt-message').text(opts.message || '').toggleClass('is-hidden', !opts.message);
        setLabel('#text-prompt-label', opts.label || '', !!opts.required);
        $('#text-prompt-help').text(opts.help || '').toggleClass('is-hidden', !opts.help);
        $input.val(opts.value || '').attr('placeholder', opts.placeholder || '');
        // Null clears it, so a cap never leaks into another caller of this prompt.
        $input.attr('maxlength', opts.maxlength || null);
        // Pair the name with the password for a password manager while the identity
        // dialog is open; off for every other caller, so a plain prompt is not saved.
        $input.attr('autocomplete', pw ? 'username' : 'off');
        if (opts.submitLabel) { $ok.text(opts.submitLabel); }

        $pwField.toggleClass('is-hidden', !pw);
        // Reset the reveal each open, so a prior "shown" state cannot expose the next password.
        $pw.val('').attr('type', 'password');
        $pwField.find('.input-reveal i').attr('class', 'ph ph-eye');
        $pwError.addClass('is-hidden').text('');
        if (pw) {
            setLabel('#text-prompt-password-label', pw.label || '', !!pw.required);
            $('#text-prompt-password-help').text(pw.help || '').toggleClass('is-hidden', !pw.help);
            $pw.attr('placeholder', pw.placeholder || '').attr('autocomplete', pw.autocomplete || 'off');
        }
        $langField.toggleClass('is-hidden', !language);
        if (language) {
            setLabel('#text-prompt-language-label', language.label || '', false);
            // Rebuilt each open: a blank "host default" option, then one per language.
            $lang.empty();
            $('<option>').val('').text(language.hostDefaultLabel || '').appendTo($lang);
            const options = language.options || {};
            Object.keys(options).forEach(function (code) {
                $('<option>').val(code).text(options[code]).appendTo($lang);
            });
            $lang.val(language.value || '');
        }

        // The asterisk legend shows whenever a field on screen is starred.
        $('#text-prompt-required-note').toggleClass('is-hidden', !(opts.required || (pw && pw.required)));
        // A left-pushed quiet action (e.g. log out), shown only when the caller
        // asks for one, with an optional leading icon; its click rejects with
        // { secondary: true } so the caller tells it apart from a plain cancel.
        $secondary.toggleClass('is-hidden', !opts.secondaryLabel).empty();
        if (opts.secondaryLabel) {
            if (opts.secondaryIcon) {
                $secondary.append($('<span class="icon">').append($('<i>').addClass('ph ' + opts.secondaryIcon)));
            }
            $secondary.append($('<span>').text(opts.secondaryLabel));
        }

        // Namespaced so a prior, unclosed prompt leaves no handler behind.
        function teardown() {
            $modal.removeClass('is-active');
            $pwField.addClass('is-hidden');
            $langField.addClass('is-hidden');
            $('#text-prompt-required-note').addClass('is-hidden');
            $pw.val('').attr('type', 'password');
            $ok.off('.prompt');
            $secondary.off('.prompt');
            $modal.find('.text-prompt-cancel, .modal-background').off('.prompt');
            $input.off('.prompt');
            $pw.off('.prompt');
            $(document).off('keydown.prompt');
        }
        function okDisabled() {
            if (!$input.val().trim()) { return true; }
            return !!(pw && pw.required && !$pw.val());
        }
        // Fold the chosen language into whatever object the prompt resolves.
        function withLanguage(result) {
            if (language && result && typeof result === 'object') { result.language = $lang.val(); }
            return result;
        }
        function accept() {
            if (okDisabled()) {
                return; // Save stays inert on a blank name or a missing required password.
            }
            const value = $input.val().trim();
            if (!pw) {
                teardown();
                d.resolve(value);
                return;
            }
            const values = { value: value, password: $pw.val() };
            const chosen = withLanguage(values);
            $pwError.addClass('is-hidden').text('');
            if (!pw.onSubmit) {
                teardown();
                d.resolve(chosen);
                return;
            }
            // Async: the dialog stays open and shows the reason if the submit fails
            // (a wrong password, a taken name), so the singer can try again.
            $ok.prop('disabled', true);
            pw.onSubmit(values)
                .done(function (result) { teardown(); d.resolve(withLanguage(result || chosen)); })
                .fail(function (message) {
                    $pwError.text(message || window.translations.errorLabel).removeClass('is-hidden');
                    $ok.prop('disabled', okDisabled());
                });
        }
        function dismiss() {
            teardown();
            d.reject();
        }
        function chooseSecondary() {
            teardown();
            d.reject({ secondary: true });
        }

        $ok.on('click.prompt', accept);
        $secondary.on('click.prompt', chooseSecondary);
        $modal.find('.text-prompt-cancel, .modal-background').on('click.prompt', dismiss);
        function onKey(e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                accept();
            }
        }
        $input.on('keydown.prompt', onKey);
        $pw.on('keydown.prompt', onKey);
        // On document, so Escape still closes when the dialog opens with no field focused.
        $(document).on('keydown.prompt', function (e) {
            if (e.key === 'Escape') { e.preventDefault(); dismiss(); }
        });
        function refreshOk() { $ok.prop('disabled', okDisabled()); }
        $input.on('input.prompt', refreshOk);
        $pw.on('input.prompt', refreshOk);

        refreshOk();
        $modal.addClass('is-active');
        // Focus what needs input: the password to log in, a single-value name to
        // retype, an empty name to join. A filled profile opens neutral.
        if (pw && pw.required && $input.val().trim()) {
            $pw.trigger('focus');
        } else if (opts.selectValue !== false) {
            $input.trigger('focus').trigger('select');
        } else if (!$input.val().trim()) {
            $input.trigger('focus');
        }
        return d;
    };

    // Reusable clickable confirm over #confirm-modal, the yes/no companion to
    // promptForText. Resolves on confirm, rejects on cancel/Escape/background, so
    // callers attach .done() and leave .fail() off. danger reddens the confirm
    // and focuses cancel, so a stray Enter cannot fire a destructive action.
    // confirmIcon names a Phosphor glyph shown on the confirm button.
    window.confirmAction = function (opts) {
        opts = opts || {};
        const d = $.Deferred();
        const $modal = $('#confirm-modal');
        if (!$modal.length) {
            return d.reject();
        }
        const $ok = $('#confirm-ok');
        const $cancel = $modal.find('.confirm-cancel');

        $('#confirm-title').text(opts.title || '');
        $('#confirm-message').text(opts.message || '').toggleClass('is-hidden', !opts.message);
        // An irreversibility line, set apart from the question so it is read on
        // its own rather than tailing the sentence. The text has its own span so
        // the icon beside it survives the rewrite.
        $('#confirm-warning-text').text(opts.warning || '');
        $('#confirm-warning').toggleClass('is-hidden', !opts.warning);
        $('#confirm-ok-text').text(opts.confirmLabel || '');
        // Whole-class rewrite so no earlier glyph lingers.
        const $okIcon = $('#confirm-ok-icon');
        $okIcon.find('i').attr('class', opts.confirmIcon ? 'ph ' + opts.confirmIcon : 'ph');
        $okIcon.toggleClass('is-hidden', !opts.confirmIcon);
        // Primary when not danger, so it never reads as the plain Cancel.
        $ok.toggleClass('is-danger', !!opts.danger).toggleClass('is-primary', !opts.danger);

        function teardown() {
            $modal.removeClass('is-active');
            $ok.off('.confirm');
            $cancel.off('.confirm');
            $modal.find('.modal-background').off('.confirm');
            $(document).off('keydown.confirm');
        }
        function accept() { teardown(); d.resolve(); }
        function dismiss() { teardown(); d.reject(); }

        $ok.on('click.confirm', accept);
        $cancel.on('click.confirm', dismiss);
        $modal.find('.modal-background').on('click.confirm', dismiss);
        $(document).on('keydown.confirm', function (e) {
            if (e.key === 'Escape') { e.preventDefault(); dismiss(); }
        });

        $modal.addClass('is-active');
        // A focused button answers Enter natively, so focusing cancel on a danger
        // dialog is what keeps Enter from confirming it.
        (opts.danger ? $modal.find('footer .confirm-cancel') : $ok).trigger('focus');
        return d;
    };

    // A name's lock state, for the dialog to decide claim vs log in vs plain.
    function fetchSingerStatus(name) {
        return $.getJSON(window.pikaraokeConfig.statusUrl, { name: name || '' });
    }

    // Carry out the password half of the dialog for the name as typed at save.
    // Resolves { name, action, authed }; rejects with a message the dialog shows.
    function submitIdentity(values) {
        const t = window.translations;
        const cfg = window.pikaraokeConfig;
        const name = values.value;
        const password = values.password;
        const out = $.Deferred();
        fetchSingerStatus(name).always(function (status) {
            status = (status && typeof status === 'object') ? status : {};
            function fail(xhr) { out.reject((xhr.responseJSON && xhr.responseJSON.error) || t.errorLabel); }
            if (status.protected && !status.authenticated) {
                if (!password) { return out.reject(t.passwordNeeded); }
                $.ajax({ url: cfg.loginUrl, method: 'POST', data: { name: name, password: password } })
                    // Adopt the server's canonical name, so logging in as "andrew"
                    // keeps the owner's stored "Andrew" rather than overwriting it.
                    .done(function (resp) { out.resolve({ name: (resp && resp.name) || name, action: 'login', authed: true }); })
                    .fail(fail);
            } else if (password) {
                // Changing an existing lock when already logged in to it; claiming otherwise.
                const action = (status.protected && status.authenticated) ? 'change' : 'claim';
                $.ajax({ url: cfg.passwordUrl, method: 'POST', data: { name: name, password: password } })
                    .done(function () { out.resolve({ name: name, action: action, authed: true }); })
                    .fail(fail);
            } else if (status.required && !status.protected) {
                // Only a name with no lock yet must set one; an owner leaving it blank keeps theirs.
                out.reject(t.passwordNeeded);
            } else {
                out.resolve({ name: name, action: 'plain', authed: false });
            }
        });
        return out;
    }

    // Identity dialog: name plus, when the name lock calls for it, a password to
    // claim a name, log in to one, or change one. Resolves { name, action, authed };
    // action is "login", "claim", "change", or "plain" (a bare name change the caller handles).
    window.promptForIdentity = function (opts) {
        opts = opts || {};
        const t = window.translations;
        const d = $.Deferred();
        fetchSingerStatus(opts.value || '').always(function (status) {
            status = (status && typeof status === 'object') ? status : {};
            const mustLogin = !!(status.protected && !status.authenticated);
            const mustSet = !!(status.required && !status.protected);
            // The owner on their own device: the field becomes an optional "change password".
            const isOwner = !!(status.protected && status.authenticated);
            // Always offered now -- to log in, to claim, as an optional upgrade, or to
            // change an existing lock. Removing a lock stays an admin act, never shown here.
            const pw = {
                label: isOwner ? t.passwordChangeLabel : t.passwordLabel,
                placeholder: t.passwordPlaceholder,
                // No help when a password is simply required: the dialog already says so.
                help: mustLogin ? t.passwordLoginHelp
                    : mustSet ? ''
                    : isOwner ? t.passwordChangeHelp
                    : t.passwordOptionalHelp,
                required: mustLogin || mustSet,
                autocomplete: mustLogin ? 'current-password' : 'new-password',
                onSubmit: submitIdentity
            };
            const languageWas = status.language || '';
            const language = opts.showLanguage ? {
                label: t.languageLabel,
                hostDefaultLabel: t.languageHostDefault,
                options: (window.pikaraokeConfig && window.pikaraokeConfig.languages) || {},
                value: languageWas
            } : null;
            // The name is always required; its asterisk and the password's share one legend.
            // selectValue false: multi-field dialog, so no name preselect.
            window.promptForText(Object.assign({}, opts, { password: pw, language: language, required: true, selectValue: false }))
                .done(function (res) {
                    const out = typeof res === 'string'
                        ? { name: res, action: 'plain', authed: false }
                        : res;
                    // The prior choice, so the caller reloads only on a real change.
                    if (opts.showLanguage) { out.languageWas = languageWas; }
                    d.resolve(out);
                })
                .fail(function (reason) { d.reject(reason); });
        });
        return d;
    };

    /**
     * Initialize SPA navigation
     */
    function init() {
        // Prevent double initialization
        if (isInitialized) {
            console.log('SPA Navigation already initialized, skipping');
            return;
        }

        // Handle navigation clicks
        attachNavListeners();

        // Handle browser back/forward buttons
        window.addEventListener('popstate', handlePopState);

        // Also before a full-page leave, which no SPA navigation records.
        window.addEventListener('pagehide', rememberLocation);

        // Ensure hamburger menu works across all pages
        initHamburgerMenu();

        // Initialize username change handler
        initUsernameHandler();

        // Initialize queue management handlers
        initQueueHandlers();

        // Mark initial page load
        if (window.history.state === null) {
            window.history.replaceState({ path: currentPath }, '', currentPath);
        }

        isInitialized = true;
        console.log('SPA Navigation initialized');
    }

    /**
     * Initialize hamburger menu with event delegation
     * This ensures it works reliably across all page transitions
     */
    function initHamburgerMenu() {
        // Remove any existing handlers first to avoid duplicates
        $(document).off('click', '.navbar-burger');

        // Bind with event delegation
        $(document).on('click', '.navbar-burger', function(e) {
            e.preventDefault();
            e.stopPropagation();
            $('.navbar-burger').toggleClass('is-active');
            $('.navbar-menu').toggleClass('is-active');
        });

        // Close the open menu on a click outside it or the burger.
        $(document).off('click.navbarOutside');
        $(document).on('click.navbarOutside', function(e) {
            if (!$('.navbar-menu').hasClass('is-active')) return;
            if ($(e.target).closest('.navbar-menu, .navbar-burger').length) return;
            $('.navbar-burger').removeClass('is-active');
            $('.navbar-menu').removeClass('is-active');
        });
    }

    /**
     * Initialize username change handler with event delegation
     * This ensures it works reliably across all page transitions
     */
    function initUsernameHandler() {
        // Remove any existing handlers first to avoid duplicates
        $(document).off('click', '.js-open-identity');

        // Bind with event delegation. The class, not the id, is the hook: the
        // navbar item and the Home idle "Join in" link both carry it and open
        // the one dialog. #current-user keeps its id for setCurrentUser.
        $(document).on('click', '.js-open-identity', function(e) {
            e.preventDefault();
            const currentName = Cookies.get("user") || "";
            const joining = !currentName;
            const t = window.translations;
            window.promptForIdentity({
                title: joining ? t.identityJoinTitle : t.identityProfileTitle,
                label: t.usernameLabel,
                // Under the field: the privacy note when joining, the warning that
                // a save renames you everywhere when editing an existing name.
                help: joining ? t.usernameHelp : t.identityRenameNote,
                placeholder: t.usernamePlaceholder,
                maxlength: window.pikaraokeConfig.singerNameMaxLength,
                submitLabel: joining ? t.identityJoinAction : t.identityProfileAction,
                // Log out clears the name on this device and nothing else; offered
                // only when there is a name to clear.
                secondaryLabel: joining ? null : t.identityLogout,
                secondaryIcon: joining ? null : 'ph-sign-out',
                // At the gate too, so a non-reader can switch before the host's language sticks.
                showLanguage: true,
                value: currentName
            }).done(function (res) {
                // A saved-language change needs a full reload: Babel renders server-side.
                const langChanged = ('language' in res) && (res.language || '') !== (res.languageWas || '');
                // Saved against the settled name, so a rename lands it on the surviving row.
                function applyLanguage(name) {
                    $.post(window.pikaraokeConfig.languageUrl, { name: name, language: res.language || '' })
                        .always(function () { window.location.reload(); });
                }
                if (res.action === 'login' || res.action === 'claim' || res.action === 'change') {
                    // The device is now logged in to the name; a cookie write, no move.
                    const changed = window.setIdentity(res.name);
                    const msg = res.action === 'claim' ? t.passwordSet
                        : res.action === 'change' ? t.passwordChanged
                        : t.loggedIn.replace('{name}', res.name);
                    window.showNotification(msg, 'is-success');
                    if (langChanged) { applyLanguage(res.name); return; }
                    // Claiming the current name also unlocks the playlists view.
                    if ((changed || document.getElementById("playlist-page")) && window.spaNavigation) {
                        window.spaNavigation.rerender();
                    }
                } else if (joining) {
                    // Name cookie first, so the reload's get_locale finds the saved language.
                    const changed = window.setIdentity(res.name);
                    if (langChanged) { applyLanguage(res.name); return; }
                    if (changed && window.spaNavigation) {
                        window.spaNavigation.rerender();
                    }
                } else if (langChanged) {
                    // Rename first, so the language saves onto the name that survives.
                    changeIdentity(currentName, res.name, applyLanguage);
                } else {
                    changeIdentity(currentName, res.name);
                }
            }).fail(function (reason) {
                if (reason && reason.secondary) {
                    logout();
                }
            });
            // Remove focus from the link to prevent CSS focus styling (black background)
            $(this).blur();
        });
    }

    /**
     * Log the singer out on this device: end any server-side login, forget the
     * name cookie, revert the navbar to "Join in" and re-render with no singer.
     * The server session must be dropped too, or a protected name stays
     * authenticated here and re-joining it skips the password. The singer's
     * stored data is untouched and reappears when the name is typed (and, if
     * protected, the password re-entered) again.
     */
    function logout() {
        $.post(window.pikaraokeConfig.logoutUrl).always(function () {
            Cookies.remove('user', { path: window.pikaraokeConfig.cookiePath });
            window.clearCurrentUser();
            if (window.spaNavigation) {
                window.spaNavigation.rerender();
            }
        });
    }

    /**
     * Rename the singer this device is holding. The server moves the queue, the
     * song on screen, history and favourites onto the new name and says what it
     * did; this device's cookie follows on success. A name already owned by
     * another singer is refused -- that collapse is the KJ's to make.
     * @param {string} oldName - The name currently in the cookie
     * @param {string} newName - The name the singer typed
     * @param {function} [onSettled] - Called with the settled name on success in place
     *   of re-rendering, so a caller that will reload (a language change) runs after the move.
     */
    function changeIdentity(oldName, newName, onSettled) {
        const t = window.translations;
        $.ajax({
            url: window.pikaraokeConfig.renameUrl,
            method: 'POST',
            data: { old_name: oldName, new_name: newName }
        }).done(function (resp) {
            if (!resp || !resp.success) {
                return;
            }
            const changed = window.setIdentity(resp.name);
            if (resp.action === 'renamed') {
                window.showNotification(t.identityRenamed.replace('{name}', resp.name), 'is-success');
            }
            if (onSettled) {
                onSettled(resp.name);
                return;
            }
            if (changed && window.spaNavigation) {
                window.spaNavigation.rerender();
            }
        }).fail(function (xhr) {
            // The server names the reason (taken, reserved, not yours); show it.
            const err = xhr.responseJSON && xhr.responseJSON.error;
            window.showNotification(err || t.errorLabel, 'is-warning');
        });
    }

    /**
     * Initialize queue management handlers with event delegation
     * This ensures they work reliably across all page transitions
     */
    function initQueueHandlers() {
        // Remove any existing handlers first to avoid duplicates
        $(document).off('click', '.confirm-clear');
        $(document).off('click', '.confirm-delete-file');
        $(document).off('click', '.add-random');

        // Clear queue confirmation
        $(document).on('click', '.confirm-clear', function(e) {
            e.preventDefault();
            var href = this.href;
            var t = window.translations || {};
            window.confirmAction({
                title: t.clearQueueTitle,
                message: t.confirmClearQueue,
                warning: t.cannotBeUndone,
                confirmLabel: t.clearQueueAction,
                confirmIcon: 'ph-trash',
                danger: true
            }).done(function () {
                $.post(href);
            });
        });

        // Delete song file from library confirmation (full page navigation)
        $(document).on('click', '.confirm-delete-file', function(e) {
            e.preventDefault();
            var href = this.href;
            $(this).closest('#song-options-modal').removeClass('is-active');
            var t = window.translations || {};
            window.confirmAction({
                title: t.deleteSongTitle,
                message: t.confirmDeleteFromLibrary,
                warning: t.cannotBeUndone,
                confirmLabel: t.deleteAction,
                confirmIcon: 'ph-trash',
                danger: true
            }).done(function () {
                window.postNavigate(href);
            });
        });

        // Add random songs to queue
        $(document).on('click', '.add-random', function(e) {
            e.preventDefault();
            const amount = $('#randomNumberInput').val();
            const baseUrl = `${window.pikaraokeConfig.basePath}/api/queue/addrandom`;
            $.post(`${baseUrl}/${amount}`, function (data) {
                if (!data.success) window.showNotification(data.message, 'is-warning');
            });
        });
    }

    // Songs holds its whole state (filter, sort, folder, page) in the URL, so
    // entering it from elsewhere reopens the last listing and scroll rather than
    // the bare path. Per tab only. Keyed by the first path segment.
    const REMEMBERED_SECTION = 'browse';

    function isRememberedSection(pathWithQuery) {
        let path = pathWithQuery.split('?')[0];
        const basePath = window.pikaraokeConfig.basePath;
        if (basePath && path.startsWith(basePath)) {
            path = path.substring(basePath.length) || '/';
        }
        return path.split('/')[1] === REMEMBERED_SECTION;
    }

    function rememberLocation() {
        if (!isRememberedSection(currentPath)) return;
        try {
            sessionStorage.setItem(
                'spa:lastLocation:' + REMEMBERED_SECTION,
                JSON.stringify({ url: currentPath, scrollY: window.scrollY })
            );
        } catch (e) {
            // Storage disabled or full: the bare navbar path still works.
        }
    }

    function recallLocation() {
        try {
            const raw = sessionStorage.getItem('spa:lastLocation:' + REMEMBERED_SECTION);
            return raw ? JSON.parse(raw) : null;
        } catch (e) {
            return null;
        }
    }

    /**
     * Attach click listeners to all navigation links
     */
    function attachNavListeners() {
        $(document).on('click', config.linkSelector, function(e) {
            const href = $(this).attr('href');

            // Only intercept internal links that should use SPA navigation
            if (href && !href.startsWith('http') && !href.startsWith('#') && !shouldExcludeLink(this)) {
                e.preventDefault();
                // Reopen the last listing when entering Songs from elsewhere (the
                // navbar, a home card). Links inside Songs -- Clear, "Show all",
                // the breadcrumb, a sort -- reset state, so they fall through.
                const reopen =
                    isRememberedSection(href) && !href.includes('?') && !isRememberedSection(currentPath);
                const recalled = reopen ? recallLocation() : null;
                if (recalled) {
                    navigateTo(recalled.url, true, recalled.scrollY);
                } else {
                    navigateTo(href);
                }
            }
        });
    }

    /**
     * Check if a link should be excluded from SPA navigation
     * Admin actions and system operations should do full page reloads
     * @param {HTMLElement} link - The link element
     * @returns {boolean}
     */
    function shouldExcludeLink(link) {
        const href = $(link).attr('href');
        const $link = $(link);

        // Exclude links with specific classes that use AJAX handlers
        if ($link.hasClass('no-spa') ||
            $link.hasClass('edit-button') ||
            $link.hasClass('add-song-link') ||  // Browse page add to queue
            $link.hasClass('confirm-clear') ||   // Clear queue button (has its own handler)
            $link.hasClass('confirm-delete-file') ||  // Delete song file from library (has its own handler)
            $link.hasClass('add-random')) {      // Add random songs button (has its own handler)
            return true;
        }

        // Links whose click is already handled above. Without the exclusion the SPA
        // handles it too and GETs the href, which on a POST-only route renders a
        // 405 page in place of the app.
        const basePath = window.pikaraokeConfig.basePath;
        const excludedPaths = [
            basePath + '/quit',
            basePath + '/shutdown',
            basePath + '/reboot',
            basePath + '/update_ytdl',
            basePath + '/expand_fs',
            basePath + '/api/clear_preferences',
            basePath + '/auth',
            basePath + '/batch-song-renamer', // Bulk rename page
            basePath + '/files/edit', // Edit single song
            basePath + '/files/delete', // Delete song
            basePath + '/api/queue/edit' // Queue edit actions (move up/down/top/bottom/delete)
        ];

        // Check if the href matches any excluded path
        return excludedPaths.some(path => href && href.includes(path));
    }

    /**
     * Navigate to a new page dynamically
     * @param {string} url - The URL to navigate to
     * @param {boolean} addToHistory - Whether to add to browser history
     * @param {number|null} restoreScrollY - Offset to jump to on reopen, 0 included; null scrolls to the top normally
     */
    async function navigateTo(url, addToHistory = true, restoreScrollY = null) {
        // Prevent concurrent navigations
        if (isNavigating) {
            return;
        }

        // Don't navigate if already on this page
        if (url === currentPath && addToHistory) {
            return;
        }

        isNavigating = true;

        // Record the page being left; the guards above skip it on a no-op.
        rememberLocation();

        // Close hamburger menu if open
        $('.navbar-burger').removeClass('is-active');
        $('.navbar-menu').removeClass('is-active');

        try {
            // Fetch the new page content with cache-busting to ensure fresh data
            const cacheBuster = Date.now();
            const separator = url.includes('?') ? '&' : '?';
            const fetchUrl = `${url}${separator}_=${cacheBuster}`;

            const response = await fetch(fetchUrl, {
                method: 'GET',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'Accept': 'text/html',
                    'Cache-Control': 'no-cache, no-store, must-revalidate',
                    'Pragma': 'no-cache'
                }
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const html = await response.text();

            // Parse the HTML response
            const parser = new DOMParser();
            const doc = parser.parseFromString(html, 'text/html');

            // Extract the new content
            const newContent = doc.querySelector(config.contentSelector);
            const newTitle = doc.querySelector('title');
            const newScripts = doc.querySelectorAll('script');
            const newStylesheets = doc.querySelectorAll('link[rel="stylesheet"]');
            const newInlineStyles = doc.querySelectorAll('style');

            if (newContent) {
                // Cleanup old scripts and event handlers
                cleanupOldPage();

                // Update the content
                $(config.contentSelector).html(newContent.innerHTML);

                // Update page title
                if (newTitle) {
                    document.title = newTitle.textContent;
                }

                // Update navigation highlighting
                window.highlightNavItem(url.split('?')[0]);

                // Sync the active-session ribbon, which lives outside .box
                updateSessionRibbon(doc);

                // Load external resources (CSS and JS) before executing inline scripts
                await loadExternalResources(newStylesheets, newScripts);

                // Inject inline styles from the new page
                injectInlineStyles(newInlineStyles);

                // Execute page-specific inline scripts
                executeScripts(newScripts);

                // Top, or a restored offset on reopen -- jumped, not animated.
                const isRestore = restoreScrollY !== null;
                window.scrollTo({
                    top: isRestore ? restoreScrollY : 0,
                    behavior: isRestore ? 'auto' : config.scrollBehavior,
                });

                // Update browser history
                if (addToHistory) {
                    window.history.pushState({ path: url }, '', url);
                }

                // Update current path
                currentPath = url;

            } else {
                console.error('Could not find content container in response');
                // Fallback to normal navigation
                window.location.href = url;
            }

        } catch (error) {
            console.error('Navigation error:', error);
            // Fallback to normal navigation on error
            window.location.href = url;
        } finally {
            isNavigating = false;
        }
    }

    /**
     * Handle browser back/forward button
     * @param {PopStateEvent} event
     */
    function handlePopState(event) {
        if (event.state && event.state.path) {
            navigateTo(event.state.path, false);
        } else {
            // Fallback to full page reload if no state
            window.location.reload();
        }
    }

    /**
     * Sync the active-session ribbon to match the freshly fetched page.
     * It sits above .box, so the content swap alone leaves it stale when a
     * session starts, ends, or is renamed between navigations. Written through
     * setSessionRibbon(), the same function the socket uses, so the two paths
     * cannot render the ribbon differently -- and the node is never replaced,
     * which would restart the dot's pulse animation.
     * @param {Document} doc - Parsed document of the new page
     */
    function updateSessionRibbon(doc) {
        const newText = doc.querySelector('.session-ribbon-text');
        window.setSessionRibbon(newText ? newText.textContent : '');
    }

    /**
     * Load external resources (CSS and JS files) from the new page
     * @param {NodeList} stylesheets - Link elements for stylesheets
     * @param {NodeList} scripts - Script elements
     * @returns {Promise} Resolves when all resources are loaded
     */
    async function loadExternalResources(stylesheets, scripts) {
        const loadPromises = [];

        // Load stylesheets
        stylesheets.forEach(link => {
            const href = link.getAttribute('href');
            if (href && !isResourceLoaded(href)) {
                loadPromises.push(loadStylesheet(href));
            }
        });

        // Load external scripts
        scripts.forEach(script => {
            const src = script.getAttribute('src');
            if (src && !isResourceLoaded(src)) {
                loadPromises.push(loadScript(src));
            }
        });

        // Wait for all resources to load
        await Promise.all(loadPromises);
    }

    /**
     * Check if a resource is already loaded
     * @param {string} url - The resource URL
     * @returns {boolean}
     */
    function isResourceLoaded(url) {
        // Normalize URL for comparison
        const normalizedUrl = url.split('?')[0]; // Remove query strings for comparison

        // Check if already tracked
        if (loadedResources.has(normalizedUrl)) {
            return true;
        }

        // Check if stylesheet already exists in DOM
        const existingStylesheet = document.querySelector(`link[href*="${normalizedUrl}"]`);
        if (existingStylesheet) {
            loadedResources.add(normalizedUrl);
            return true;
        }

        // Check if script already exists in DOM
        const existingScript = document.querySelector(`script[src*="${normalizedUrl}"]`);
        if (existingScript) {
            loadedResources.add(normalizedUrl);
            return true;
        }

        return false;
    }

    /**
     * Load a stylesheet dynamically
     * @param {string} href - The stylesheet URL
     * @returns {Promise}
     */
    function loadStylesheet(href) {
        return new Promise((resolve, reject) => {
            const link = document.createElement('link');
            link.rel = 'stylesheet';
            link.href = href;
            link.onload = () => {
                loadedResources.add(href.split('?')[0]);
                resolve();
            };
            link.onerror = () => {
                console.error(`Failed to load stylesheet: ${href}`);
                reject(new Error(`Failed to load stylesheet: ${href}`));
            };
            document.head.appendChild(link);
        });
    }

    /**
     * Load a script dynamically
     * @param {string} src - The script URL
     * @returns {Promise}
     */
    function loadScript(src) {
        return new Promise((resolve, reject) => {
            const script = document.createElement('script');
            script.src = src;
            script.onload = () => {
                loadedResources.add(src.split('?')[0]);
                resolve();
            };
            script.onerror = () => {
                console.error(`Failed to load script: ${src}`);
                reject(new Error(`Failed to load script: ${src}`));
            };
            document.head.appendChild(script);
        });
    }

    /**
     * Inject inline styles from the new page
     * @param {NodeList} styles - Style elements to inject
     */
    function injectInlineStyles(styles) {
        // Remove previously injected page-specific styles
        document.querySelectorAll('style[data-spa-injected]').forEach(style => {
            style.remove();
        });

        // Inject new inline styles
        styles.forEach(styleElement => {
            if (styleElement.textContent) {
                const newStyle = document.createElement('style');
                newStyle.textContent = styleElement.textContent;
                newStyle.setAttribute('data-spa-injected', 'true');
                document.head.appendChild(newStyle);
            }
        });
    }

    /**
     * Execute scripts from the new page
     * @param {NodeList} scripts - Script elements to execute
     */
    function executeScripts(scripts) {
        scripts.forEach(script => {
            // Only execute inline scripts
            // External scripts have already been loaded by loadExternalResources
            if (script.textContent && !script.src) {
                try {
                    // Create a new script element to ensure execution
                    const newScript = document.createElement('script');
                    newScript.textContent = script.textContent;

                    // Execute the script
                    document.body.appendChild(newScript);

                    // Clean up immediately
                    document.body.removeChild(newScript);
                } catch (error) {
                    console.error('Error executing script:', error);
                }
            }
        });
    }

    /**
     * Cleanup old page resources before loading new content
     */
    function cleanupOldPage() {
        // Remove old event handlers on elements that will be replaced
        $(config.contentSelector).off();

        // Drop this page's socket listeners; the socket itself and base.html's
        // permanent handlers persist.
        pageSocketSubs.forEach(function (sub) {
            if (window.socket) {
                window.socket.off(sub[0], sub[1]);
            }
        });
        pageSocketSubs = [];
    }

    window.spaNavigation = {
        /**
         * The browse filter replaces the URL in place as the query narrows. Without
         * telling the navigator, currentPath still names the URL the page loaded with,
         * so a link whose href happens to equal the rewritten URL -- the alpha bar's
         * "Show all", the "Songs" navbar item -- hits the "already here" early return
         * in navigateTo and silently does nothing.
         */
        setCurrentPath: function(path) {
            currentPath = path;
        },
        // base.html calls this on first load; SPA transitions call it internally.
        updateNavHighlight: window.highlightNavItem,

        /**
         * Re-render the current page from the server, after an action changed what
         * it shows. addToHistory is false, or navigateTo's "already here" guard
         * turns re-rendering the page you are on into a no-op.
         */
        rerender: function() {
            return navigateTo(currentPath, false);
        }
    };

    // Initialize when DOM is ready
    $(document).ready(function() {
        init();
    });

})();
