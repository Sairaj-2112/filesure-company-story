## Assumptions

### Slash-formatted dates

In the supplied sample dataset, dates written with slashes are read as **DD/MM/YYYY**. For example, `29/10/2019` means 29 October 2019.

This is an assumption made for this dataset, not a universal rule. The app applies the same reading to any uploaded file, so a file that uses MM/DD/YYYY could be read incorrectly. For example, `05/06/2019` would be read as 5 June, not 6 May.

The original JSON file is not modified.