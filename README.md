## Assumptions

### Slash-formatted dates

In the supplied sample dataset, dates written with slashes are read as **DD/MM/YYYY**. For example, `29/10/2019` means 29 October 2019.

This is an assumption made for this dataset, not a universal rule. The app applies the same reading to any uploaded file, so a file that uses MM/DD/YYYY could be read incorrectly. For example, `05/06/2019` would be read as 5 June, not 6 May.

The original JSON file is not modified.

### Data-quality screening thresholds

Year-on-year revenue is flagged for verification if it falls by more than 50% or rises by more than 200%. These are screening thresholds defined for this project, not accounting or regulatory standards. A flag does not mean a figure is wrong.

### Financial years and missing records

Financial years are taken to run from 1 April to 31 March. "Missing" means a record is not present in the supplied file. It does not indicate legal non-compliance.