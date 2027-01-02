# Prospective synthetic forecast evaluation

Independent evaluator froze these SHA-256 commitments before scoring or disclosing cases to model authors.

    validation 5a690010ce821377a1a2649de0abbe4a52568957803f1d871096731f46a96305
    holdout bdac3a46886120cf9783374c4f5bc2b7047990777ed80ceff539436d3dd583b8
    protocol 86a4a63941c6ebf0d52ba7168d4f70293c4c7699673d19681d85249b5f8e6003
    generator 0d8226e803eda47e601e040f65b3ba94ab0415d5822f2ddfa13110fdef8a68d5
    scorer 86b14a48a9c6578c5b88d61c56ac97a24ae5de8c2011e1268ca84e77eaf99259

Each split covers 480 independent synthetic business-months across ten demand families.
Validation spans 2021–22 and final evaluation 2023–24. Score one frozen candidate
and both controls on identical daily UTC prefixes from three complete days until first strict
overrun. Separate the 90% actual-use notification. Publish pooled and segmented errors,
warning confusion, misses by cycle, exposure, lead, reversals and movement even on failure.
No retuning between splits. Future runs on released fixtures count as regression tests.
