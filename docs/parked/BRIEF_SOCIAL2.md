# The social side, by somebody who did not build it (audit key: social)

Last gone through on 7 October (docs/SOCIAL_AUDIT.md: read it first), before most of it existed. Since then: friends, find people, the pick'em with its
groups and season, karma, levels, badges and flair, game rooms with Call it, trivia and the player of the game, watch parties, mentions and Activity,
share cards, blocking, reporting. Files: engine/social.py, socialfeed.py, gamechat.py, room.py, callit.py, trivia.py, karma.py, pickem.py, closeboard.py,
socialmod*.py or whatever moderates, web/js/social.js, web/js/chat.js, web/css/social.css, web/css/chat.css.
Make a small town on a server of your own (server.py on a spare port with a made-up accounts file; tests/ has the helpers): twelve people, a verified one, a
founder, a new free account, a member, somebody blocked, somebody muted, a deleted account, a private one. Then live a week in it.
1. Truth: every count (followers, likes, comments, unread, karma, level, streak, standings, "Top Bettors", season records) against the rows behind it, after a like is
   taken back, a post deleted, an account deleted, a name changed, a bet voided, a grade corrected. Does a table and the profile it opens say the same?
2. Grading: pick'em (a tie, a postponed game, a game moved to another day, a doubleheader, week 18 on Saturday and Sunday, a week across New Year, bowls), posted parlays
   (a void leg, a push), Call it, trivia's own answers (check fifty real questions against the box score they ask about), the player-of-the-game vote.
3. Who sees what: private and friends-only posts in search, in trending, in Activity, in a share card, through a direct address, signed out, after being blocked by either side; a member's
   pick shown to somebody free. (Security was audited on 29 December: do not redo it; a hole goes into your log only, never into a commit message, a test or a doc, and you tell
   the main chat at once in your last message.)
4. A live room on a big night: 200 messages in a minute, a message at the final whistle, two tabs, a phone that sleeps and wakes, a lost connection while typing: is
   anything lost, doubled, out of order, or scrolled away from what somebody is reading? The owner's word of 28 December: "the game chat should only be shown on the live page and
   when on a live game".
5. An empty town: a new member with no friends, a feed with three posts, a pick'em table of two. What does it say, is there one clear thing to do, does it feel dead?
6. Words and thumbs: every button, confirm, error and empty note in plain words, right in the singular; the page on a 320 px phone, on its side, in the light look, with the keyboard up.
7. Safety: is it one tap to report, block, mute; what does the owner's desk show of a report and what can they do; are betting-harm words answered kindly; is anybody under age kept out by the words we use?
Mend what is wrong, worst first, one commit each. Do not add features and do not restyle. Never post, message or sign up on the live site.
