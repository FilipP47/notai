---
title: Course Schedule
url: https://leetcode.com/problems/course-schedule/
difficulty: medium
felt: 4
tags:
  - graph
  - topological-sort
  - dfs
related:
  - two-sum
solved_on: 2026-08-12
time_spent_min: 55
complexity:
  mine:
    time: O(V + E)
    space: O(V + E)
  optimal:
    time: O(V + E)
    space: O(V + E)
inferred:
  - difficulty
  - tags
  - complexity.optimal
  - body.optimal_approach
---

## What was hard

did not see it was a cycle detection problem at all. Spent twenty
minutes trying to count prerequisites per course before giving up and
drawing it, at which point it was obviously a graph.

## My solution

Built an adjacency list, then ran an iterative DFS carrying a three
state colour per node: unvisited, on the current path, done. Hitting a
node that is on the current path is a cycle, so the answer is false.

Needed a hint to get to the three states. Two states cannot tell a
cycle from a node visited on an earlier, finished branch.

## Optimal approach (inferred)

Kahn's algorithm is the cleaner form. Compute in-degrees, push every
zero in-degree course onto a queue, and pop until the queue empties,
decrementing neighbours as you go. If fewer than `numCourses` were
popped, the leftovers are in a cycle.

Same complexity as the DFS, but the state is a counter per node rather
than a colour, and there is no recursion to unroll.
