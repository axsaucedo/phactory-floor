# Why the page of the shop was slow

The page loaded all 140 photos at once. Now it loads what is in view.

```python
def photos(shelf, first, last):
    """Only what one sees, and one row more on each side."""
    row = shelf.columns
    return shelf.photos[max(0, first - row): last + row]
```

| | Before | After |
|---|---|---|
| The first picture | 4.1 s | 0.3 s |
| The whole page | 11 s | 0.9 s |

Measured three times each on the same made-up shop.
