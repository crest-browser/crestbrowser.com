## Arrange your Mac window

- **Customize Layout.** Choose View › Layout › Customize Layout, or right-click an empty part of the sidebar, a bar or the window's frame. Drag the address field, tabs, buttons and Spaces to any edge of the window, or start from a preset such as a tab strip or an icon rail.
- **Your sizes.** Sides and bars take the size you drag them to. Each can hide until you point at its edge of the window.
- **Page Only.** View › Page Only hides every side and bar at once.
- **Tab strip.** Put your open tabs across the top or bottom, with folders and splits in the strip. Drag tabs freely between the strip, the pinned tabs and the sidebar.
- **Buttons.** About 70 actions can be buttons, with a search to find them.
    - Put a Space Selector, an Extensions list, Downloads, Archive, History, Share or Copy Link anywhere, or hold buttons inside the address field.
    - A Button Group holds up to four: side by side, stacked, two by two or with one large button.
- **Pinned extensions.** They take only the room their Space needs. Give them a size and the rest wait behind a button.
- **Less on screen.** Hide the Space's title, or leave out the address field. The command palette then opens in the middle of the window.

## iPhone, iPad and iPhone Duo

- **Tab cards.** Show your open tabs as cards with a picture of each page. Choose Grid, Stack or Deck under Open Tabs in Appearance settings, or keep Rows.
    - Swipe a card left in Stack, or up in Deck, to close its tab.
    - The pictures stay on your device. Crest never saves pictures of private tabs or of Spaces that ask for Face ID or a passcode.
- **Your own bar.** Choose what stands in the bar on iPhone, and put it at the top or the bottom of the page. Hold Tabs in the bar to customize it, or start from one of four bars.
- **More page.** The bar shrinks to the site's name while you scroll down, and comes back when you scroll up. Turn off Hide bar while scrolling in Appearance settings to keep it.
- **Layouts on iPad.** On iPad and an open iPhone Duo, start from six layouts, then drag the buttons, tabs and address where you want them.
- **Select Tabs.** Choose Select Tabs in the Space menu, then tap or slide down the circles to save, group, move or archive tabs together.
- **Reopen a tab.** Hold New Tab to reopen a tab you recently closed or to go to the Archive.
- **iPhone Duo.** Pages fill the whole closed display. Fold it halfway and your open tabs become cards on their own half, beside the page like a book or below it like a laptop.
- **Switching Spaces.** Going to another Space shows the tab you left there only while it's still loaded, and otherwise the Start Page.
- **Now Playing.** It starts as a small row, so it no longer hides your tabs when iPhone is on its side.
- **Unsaved text.** Crest asks before closing a page with text or changes that are not saved.

## Tabs and splits

- **Where tabs open.** Choose After current tab under Open new tabs at in Settings › Tabs. Links have their own setting, Open links at, which covers every link.
- **Splits in one row.** A split shows its tabs side by side in one row, and its name shows once you open it out. To list every split's tabs one under another, turn off Compact splits in Appearance.
- **Drop to combine.** Drop a tab on another to make a split on either side of it, or a folder in the middle.
- **Undo.** Archiving a group's tabs or the tabs you selected shows Undo, which puts them back where they were.
- **Recent tabs.** Control-Tab goes to the tabs you opened in the background, the latest first, then back to the page you opened them from.
- **In view.** The sidebar scrolls to the tab you switch to with a number shortcut, the recent tabs or the command palette.
- **Folders.** The menu of selected folders can archive them, move them to another Space, and pin, copy the links of or unload every tab inside them.

## Shortcuts and the command palette

- **Easier to change.** On Mac, edit a shortcut's keys in its row, find an action by pressing its keys, and set all nine tab or Space shortcuts at once.
- **Hold to repeat.** Choose for each shortcut whether holding its keys repeats the action. Holding Close Tab closes one tab.
- **Tooltips.** They name each button and show its keys as you have set them.
- **Search by what it does.** The command palette finds actions by words such as "clean up" or "organize", and ignores accents.

## Crest for Windows alpha

- **Layouts.** Pick a layout in Settings › Appearance, or arrange the window yourself with Customize Layout.
- **Show Page Only.** Hide the sidebar and every bar until you point at an edge of the window.
- **Full height.** Hide the title bar to give pages the full height of the window. Point at the top edge or press F8 to bring it back.
- **Where to get it.** Crest for Windows is still an alpha, and isn't part of the stable release. Installers for 64-bit Windows come out as [Development releases on GitHub](https://github.com/crest-browser/Crest/releases?q=prerelease%3Atrue+%22for+Windows%22).

## Security

- **Chromium 159.0.8154.113.** On Mac, this brings the 252 security fixes Google has released since 159.0.8154.59, the version in Crest 0.13. 23 of them are critical. Pages in WebKit, and Crest on iPhone and iPad, don't use Chromium.

## Fixes

- **Dragging on pages.** Dragging items on Chromium pages, such as messages in Outlook and recipients in Gmail, works again on macOS 27.3 and later.
- **Protected video.** Websites that ask about it no longer jump to WebKit and lose your sign-in. The page stays in Chromium, and Crest offers to open it in WebKit.
- **Ad blocking.** It no longer stops some embedded video players from loading in Chromium, and Crest no longer closes shortly after opening while Ad Blocking loads its rules.
- **Typing.** Typing as the command palette opens goes to the palette, and a tab change in one window no longer interrupts what you type in another. JIS Eisu and Kana keys switch input sources in Mac text fields.
- **Links from other apps.** With a window for each Space, a link opens in the window that shows its Space.
- **Printing.** Command-P in a Chromium Space prints PDFs at their original size.
- **Permissions.** When a site in full screen asks for one, the question stays up until you answer it.
- **Picture in Picture.** The video no longer drifts or clips when you resize its window.
- **Locked Spaces.** They keep page addresses hidden.
- **Sign-in prompts.** When a saved password is refused, signing in with the right one updates that login instead of saving a second copy.
- **iPhone and iPad.** Find in Page scrolls to each match, pages keep their place when the keyboard opens, and VoiceOver reaches everything in the tab list.
- **Right-to-left languages.** What you drag stays under the pointer, and arrow keys, Back and Forward go the way they point.

## Thanks

- **Contributors.** Thanks to everyone whose work is in 0.14: Peppe Bergqvist, Dmitriy Markovskiy, Andrés Botero, Marcel Ruhf, Hyunwoo Han, Gustavo Lima, HC Bille, Tony Sina and Lucas.

## Upgrading

- **Moved settings.** On Mac, the sidebar's side, the address bar's place, spacing, corners and pins per row are in Customize Layout now, instead of in Appearance. The layout you have carries over.
- **One address bar for a split.** With the address bar on top, one bar serves the focused card, instead of a bar on every card.
- **Old WebKit rules.** If a website still opens in WebKit because of protected video, remove its rule in Settings, under Engines.
- **Requirements.** Crest for Mac needs macOS 15 Sequoia or later, on Apple silicon or Intel, and iPhone and iPad need iOS or iPadOS 26.1 or later.
