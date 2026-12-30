# Policy search

How often the right passage is among the first results, for questions as customers
write them. Model: `intfloat/multilingual-e5-small` at `614241f`, 8-bit. In the product the agent
writes the search question itself, so these numbers are the harder case.

| Language | First | First 3 | First 5 |
|---|---|---|---|
| English | 10/18 | 15/18 | 16/18 |
| Bangla | 8/12 | 10/12 | 11/12 |
| Romanized Bangla | 3/12 | 5/12 | 6/12 |
| German | 8/12 | 9/12 | 10/12 |
| **All** | 29/54 | 39/54 | 43/54 |

## Why vectors only

The same questions with other methods, right passage among the first 5:

| Method | English | German | Bangla | Romanized Bangla | All |
|---|---|---|---|---|---|
| Vectors, 8-bit model (chosen) | 16/18 | 10/12 | 11/12 | 6/12 | 43/54 |
| Vectors, full-size model | 17/18 | 10/12 | 11/12 | 7/12 | 45/54 |
| Vectors and full-text together | 14/18 | 10/12 | 10/12 | 9/12 | 43/54 |
| PostgreSQL full-text | 11/18 | 10/12 | 9/12 | 8/12 | 38/54 |

Adding full-text changed nothing overall, so the simpler method won. The full-size
model is four times larger for 2 more hits, which 54 questions cannot tell from
chance. Romanized Bangla is the weak spot: the agent therefore asks its search
question in English, German or Bangla script.
