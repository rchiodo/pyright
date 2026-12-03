from email.policy import EmailPolicy
from email.message import EmailMessage

class P(EmailPolicy):
    utf8 = True

P()
reveal_type(P())
EmailPolicy()
m = EmailMessage(policy=P())
