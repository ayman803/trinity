# Trinity 2.0: the trial hour on AWS, click by click

For Ayman. About 5 minutes of clicking, in the browser, on any computer.
You type no password or key anywhere but on AWS's own sign-in page, and
you never send one to anybody.

**What it does:** AWS rents one small machine (4 cores) for about an hour
and a quarter. It lets Trinity play herself, saves the positions in a
private storage box of yours, and deletes itself, its disk included (not just
switched off: gone). Two separate timers see to that, the later one after
95 minutes, whatever happens. **Cost: well under
$1** (at most about 25 cents an hour).

## Before anything: two-step sign-in must be on

The advisor gave you the steps for it. It is on when the AWS page
**Security credentials** (click your account name at the top right, then
**Security credentials**) shows one device under **Multi-factor
authentication (MFA)**. Until then, do not start Part 1: this account can
charge your card.

## Part 1: start it

1. Open this page and sign in to GitHub if it asks:
   https://github.com/ayman803/trinity/blob/main/cloud/turn-zero-trial.yaml
   At the top right of the grey bar above the text, click the button with
   an arrow pointing down (its hint says **Download raw file**). The file
   `turn-zero-trial.yaml` lands in your **Downloads** folder.
2. Open this page and sign in to AWS if it asks:
   https://us-east-2.console.aws.amazon.com/cloudformation/home?region=us-east-2#/stacks/create
   The heading says **Create stack**. At the top right it should say
   **Ohio** (or us-east-2).
3. Leave **Choose an existing template** as it is. Under **Specify
   template** click **Upload a template file**, then **Choose file**, pick
   `turn-zero-trial.yaml` from Downloads, and click the orange **Next**.
4. In the box **Stack name** type `trinity-trial`. Change nothing else.
   Click **Next**.
5. Change nothing on the next page. If at its bottom there is a box
   beginning **I acknowledge that AWS CloudFormation might create IAM
   resources**, tick it. Click **Next**.
6. On the last page scroll to the bottom. (If the box from step 5 is here
   instead, tick it.) Click the orange **Submit**.

**It worked** when, after about 3 minutes, the status on the left under
`trinity-trial` turns green and says **CREATE_COMPLETE** (the round-arrow
button refreshes it). You can then close the page; nothing depends on your
computer.
**It did not work** if it turns red or says ROLLBACK: send a screenshot of
the **Events** tab. Nothing is running then, and nothing costs money.

## Part 2: an hour and a half later

1. Open https://us-east-2.console.aws.amazon.com/cloudformation/home?region=us-east-2#/stacks
   and click `trinity-trial`, then the tab **Outputs**, then the link in
   the column **Value**.
2. Click the folder **trial/**, then the file name **report.txt**, then
   the button **Open** (top right). Send a screenshot of that text.
3. Go back one page (to the folder), tick the box left of
   **trial-001.data**, and click **Download** above the list. If a file of
   about 10 MB lands in Downloads, the way home for the big run is proven.
   Say "it downloaded"; the file itself is not needed and may be deleted.

4. **See that the machine is gone.** Open
   https://us-east-2.console.aws.amazon.com/ec2/home?region=us-east-2#Instances:
   The line `trinity-turn-zero-trial` must say **Terminated** (it vanishes
   from the list after about an hour, which is just as good). Then open
   https://us-east-2.console.aws.amazon.com/ec2/home?region=us-east-2#Volumes:
   The list of disks must be empty. If the machine still says **Running**
   two hours after the start: tick it, click **Instance state** at the top
   right, then **Terminate (delete) instance**, and tell me.
5. **See who paid.** A day later open
   https://us-east-1.console.aws.amazon.com/billing/home#/credits
   and send a screenshot: it shows whether the credit covered the trial.
   The big run is not started before that is known.

If any page looks different from this, stop there and send a screenshot.
