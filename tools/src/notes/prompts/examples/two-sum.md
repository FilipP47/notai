---
title: Two Sum
url: https://leetcode.com/problems/two-sum/
difficulty: easy
felt: 3
tags:
  - array
  - hashing
related:
solved_on: 2026-08-09
time_spent_min: 40
complexity:
  mine:
    time: O(n log n)
    space: O(n)
  optimal:
    time: O(n)
    space: O(n)
inferred:
  - difficulty
  - complexity.optimal
---

## What was hard

kept trying to sort before realising I needed the original indices.

## My solution

Sorted a copy alongside the original indices, then walked two pointers
inwards until the pair summed to the target. Correct, but the sort is
doing work the problem does not need.

The index bookkeeping is the part that bit me: after sorting, position
in the sorted array says nothing about position in the input.

## Optimal approach

One pass with a hash map from value to index. For each number, look up
`target - n` before inserting `n`, which also handles a pair of equal
values such as `[3, 3]` without a special case.

Checking before inserting is the whole trick. Insert first and a number
matches itself.
