# Starmine-X Iris

GKBench v67 results recorded in Hong Kong on 16 December 2026. The poster uses the HIF Core leaderboard order in the archived display snapshot. The four collection rows link to eight official runs. HIF is the only row labeled Core.

The two score columns come from GKBench's ratio to its oracle. The bars use the geometric mean of Iris scores divided by Prism scores on shared deals with two positive scores, minus one. Each eligible deal gets equal weight across the four sets. HIF accounts for 960 of 1,371 pairs. The 1.79% combined change is calculated for this graphic. GKBench does not award a combined rank.

One Idol Road deal was missing on both runs. One Hajime deal scored 18 for Iris and zero for Prism. Neither enters the matched geometric comparison. The HIF error bar is one standard error in percentage points.

## Reproduction

The included benchmark.json contains all data required for the posters. The original artwork was created using built-in image generation with the included art-direction.txt. Text, symbols and plots are typeset separately. To regenerate both PDFs and PNGs on macOS, set PW_PACKAGE to the installed Playwright package and PRINT_CHROME to a compatible Chromium executable. Run sh source/export.sh from the infographic folder. The layout uses Helvetica Neue, Baskerville and PingFang SC.

The optional data.py script rebuilds benchmark.json in the original local experiment directory from the archived official scoreboards, paired.csv files and HIF display.json. It does not require a login or contact GKBench.

## Technical figures

The 11-section A0 atlas, the gate detail and the bilingual results use separate layout scripts. From the infographic directory, set PRINT_CHROME to a Chromium executable and PW_PACKAGE to a Playwright installation. The included SVG files contain the TeX equation outlines.

```sh
sh source/atlas/render.sh
sh source/method/render.sh
sh source/export.sh
```

The technical figures read the example.json files in their respective directories. The release verifier checks these against the practice archive. The original results ZIP contains only the bilingual results and their initial layout sources. Use the source directory here for the complete figure set.
