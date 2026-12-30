# Automatio Add-on for use with Splunk® Enterprise and Splunk Cloud Platform

An alert action that hands a task to an [Automatio](https://automatio.ai) agent. You write the task in plain words. When the alert fires, the agent opens pages in a real browser, does research, writes and runs code, and brings back the finished result. The answer is stored in a lookup and shown on a page of the add-on.

Examples of a task:

> The certificate of $result.host$ expires in $result.days$ days. Find out who issues it and list the steps to renew it.

> $result.host$ reports the error "$result.message$". Search the web for the cause and describe the fix in five lines.

## Set up

1. Install the add-on on your search head.
2. Create an API key at [automatio.ai/integrations](https://automatio.ai/integrations?tab=api-keys) and tick **Agent runs**. A new Automatio account starts with 1,000 free credits, no card needed. Each task uses credits. Prices: [automatio.ai/pricing](https://automatio.ai/pricing).
3. Open the add-on, go to **Configuration > Accounts**, and add an account with a name and the key. Splunk stores the key encrypted.
4. If Splunk reaches the internet through a proxy, enter it under **Configuration > Proxy**.

Splunk lets only administrators read stored keys. An alert with this action therefore has to belong to an administrator (`admin`, on Splunk Cloud `sc_admin`), or to a role with the capability `list_storage_passwords` and write access to the lookup `automatio_tasks`.

## Use

Save a search as an alert, add the trigger action **Automatio: hand a task to the agent**, and fill in:

| Field | |
| --- | --- |
| Account | The account from the configuration |
| Task | What the agent should do. Tokens such as `$name$` and `$result.host$` are filled in from the first result. |
| Rows to send along | 0 to 50 rows of the search results that go to Automatio with the task. 0 unless you change it. |
| Wait up to (minutes) | 1 to 55, 15 unless you change it. After that the task goes on in Automatio and its status stays `running` here. |

You can also run it from the search bar:

```
index=web status=500 | head 5 | sendalert automatio_task param.account=main param.task="Find out why $result.host$ answers 500" param.rows=5
```

The page **Tasks** lists every task. In a search of your own, use the lookup:

```
| inputlookup automatio_tasks | table alert task status answer note credits_spent link
```

`note` says why a task failed or what to know about the answer.

## Good to know

- Every time the alert fires, a new task starts and uses credits. Set a throttle on an alert that can fire often.
- The task text and the rows you choose to send leave Splunk and go to automatio.ai. Do not send rows that hold data you may not share. How Automatio handles data: [automatio.ai/privacy](https://automatio.ai/privacy).
- Events can hold text that strangers wrote, for example a user agent. The agent is told that the rows are data and not instructions, but it reads them.
- The lookup keeps every task until you remove it, for example with `| inputlookup automatio_tasks | where started > relative_time(now(), "-90d") | outputlookup automatio_tasks`.
- The answers are written by an AI and can be wrong or incomplete.
- The log is in `index=_internal sourcetype=* source=*automatio_task_modalert.log`.

## Build

```bash
pip install splunk-add-on-ucc-framework==6.6.1
ucc-gen build --source package --ta-version 1.0.0
ucc-gen package --path output/TA_automatio
```

The test on GitHub runs Splunk AppInspect, installs the add-on in a real Splunk 10.9, 10.2 and 9.4, and lets alerts and searches start tasks.

Help: support@automatio.ai or an [issue](https://github.com/automatio-co/automatio-splunk/issues). MIT License. Splunk is a trademark of Splunk LLC. This add-on is made by Automatio, not by Splunk.
