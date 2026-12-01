from sequences import bonus_anticipation
assert bonus_anticipation(9,4,1,0)==5
assert bonus_anticipation(9,4,.6,0)==3
assert bonus_anticipation(9,4,.3,2)==0
assert bonus_anticipation(3,4,1,0)==0
assert bonus_anticipation(9,4,1,2)==3
print('Anticipation : différentiel, risque et absence de double comptage OK')
