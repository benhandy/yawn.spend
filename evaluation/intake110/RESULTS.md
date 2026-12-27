# Intake evaluation results

Frozen panel 2d4b847, integrated as b3b3c7a. The original reader accepted 3 of 37 eligible daily layouts and both bills in the main split. It held all 51 required cases. Manual recognition was expanded without changing the scheduled contract.

The first server candidate ae6aa1b passed all 90 main and all 69 reserved cases. These include 50 original daily successes, 4 exact bills and 105 required rejections across both splits. No wrong financial results or unsafe accepts. The first separate browser routing measurement found only 34/50 eligible daily exports. After the tab delimiter fix, the same browser panel reached 50/50. That is a replay, not another blind trial. Four original discovery and holdout splits also passed, 130 cases total.

Run the following with the existing verification dependencies. Files are fictional, not provider certifications or human usability trials. Parser success and routing do not measure unassisted completion.

```sh
python -m evaluation.intake110.score main
python -m evaluation.intake110.score holdout
python -m evaluation.intake110.browser
```
