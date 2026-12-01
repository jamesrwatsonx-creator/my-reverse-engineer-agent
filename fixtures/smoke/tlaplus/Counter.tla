---- MODULE Counter ----
EXTENDS Naturals
VARIABLE n
vars == <<n>>
Init == n = 0
Step == /\ n < 2
        /\ n' = n + 1
Next == Step \/ (n = 2 /\ UNCHANGED n)
TypeOK == n \in 0..2
====
