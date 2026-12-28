# Privacy and security

| Question | Answer |
|---|---|
| What is kept? | The figures you confirm, your appliances and your tariff |
| Where? | In the server's memory, tied to your browser session |
| For how long? | Until you reload, press **Clear my data**, the session ends or the server restarts |
| Is there a database or account? | No |
| Are uploaded bills saved? | No. They are read in memory, including during text recognition |
| Are connection numbers kept? | No. They are masked for display and left out of saved bills and downloads |
| Who else handles the data? | The hosts, Streamlit Community Cloud for the main copy and Render for the backup, run the servers and may keep access logs such as IP addresses |

## Measures

- Files are identified by content, not name. PDF, JPG, PNG and CSV only, up to 5 MB, 6 PDF pages, 40 megapixels and 20,000 CSV rows.
- Text recognition stops after 90 seconds.
- Errors shown to users do not include internal details.
- Streamlit's usage statistics are off and its cross-site request protection is on.
- Fonts are served by the app, so no request goes to a font provider.
- The container runs as an ordinary user, and the app needs no secrets.

If you report a bug, please do not attach a real bill.
