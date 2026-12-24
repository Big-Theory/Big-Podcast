# Big Theory Podcast (大理论播客)

Every day, a big theory is born. Maybe from an apple, maybe from a podcast.

Website: https://big-theory.github.io/Big-Podcast/

## How it works

Everything on the site comes from the podcast's RSS feed: show name, description, covers, episode titles, dates, audio, chapters and credits. No audio is stored in this repository.

## Update the site

After publishing a new episode, open **Actions → Build site from RSS → Run workflow**. The site updates in about a minute.

## Settings

`config.json` holds what the feed does not have:

- `rss`: the feed address. While it is empty, the site shows no episodes, only the show details in `feed.xml`.
- `platforms`: links to the show on Apple Podcasts, YouTube, Spotify, 小宇宙 (Xiaoyuzhou) and 喜马拉雅 (Ximalaya).
- `issues`: where the feedback link goes. The form is in `.github/ISSUE_TEMPLATE/`.
- `music`: the text and link in the listening guide.

## Description format

Lines that start with a timestamp, such as `(08:28) Title`, become chapters. Text above them is the introduction, and text below them is shown as credits.

## Credits

The Space Grotesk, Caveat Brush and [Xiaolai](https://github.com/lxgw/kose-font) fonts are licensed under the SIL Open Font License. Platform icons are from Simple Icons, except the ones for 小宇宙 and 喜马拉雅.

To build locally: `pip install pillow fonttools brotli jieba`, then `python3 build.py`. The build cuts Xiaolai down to the characters the player shows.

Line breaks: Chinese text breaks between words, automatically. To choose the places yourself, type a zero-width space (U+200B) at each allowed break in the title or description when submitting the episode. A clause that contains one breaks only there.
