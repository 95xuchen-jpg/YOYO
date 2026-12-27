"""Fruit Troupe reward evidence, separate from operational queue completion."""
from dataclasses import dataclass
from PIL import Image
import cv2
from fruit_receipt import outcome_panel


@dataclass
class FruitRewardEvidence:
    status: str = 'not_observed'
    settled_at: float | None = None
    last_sample: float = -100

    def record(self, state, now):
        if self.status in ('receipt_observed','old_receipt_visible','expired'):
            return
        if state=='FRUIT_SETTLEMENT_WITH_RECEIPT':
            self.status='old_receipt_visible'
            return
        if state=='FRUIT_SETTLEMENT' and self.settled_at is None:
            self.settled_at=now
            self.status='settlement_observed'
        if self.settled_at is not None:
            if now-self.settled_at>15:
                self.status='expired'
            elif state=='FRUIT_RECEIPT_IN_PORT':
                self.status='receipt_observed'

    def observe(self, image, scene, now):
        if self.status in ('receipt_observed','old_receipt_visible','expired'):
            return
        if scene=='settle' and self.settled_at is None or scene=='port' and self.settled_at is not None:
            if now-self.last_sample<.35:
                return
            self.last_sample=now
            gray=Image.fromarray(cv2.cvtColor(image,cv2.COLOR_BGR2GRAY))
            self.record(outcome_panel(gray,'REWARD_PANEL' if scene=='settle' else 'UNKNOWN'),now)
