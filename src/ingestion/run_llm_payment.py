"""Preview hosted LLM extraction or apply it to a confirmed bank payment."""

import argparse
import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

from ingestion.llm_payment import (
    GROQ_URL,
    Extraction,
    extract_api_json,
    extract_image,
    extract_pdf,
)


def apply_to_payment(extracted: Extraction, bank: dict) -> dict:
    from sqlalchemy.orm import Session

    from database.connection import get_engine
    from ingestion.payment_intake import (
        PaymentInput,
        PaymentNeedsReview,
        Remittance,
        ingest_payment,
    )

    if bank.get("currency") != "EUR":
        raise PaymentNeedsReview("This SPI ledger expects a confirmed EUR bank payment.")
    if extracted.currency not in (None, "EUR"):
        raise PaymentNeedsReview("The source and bank payment have different currencies.")
    if extracted.document_kind == "unknown":
        raise PaymentNeedsReview("Confirm the source document before applying this payment.")

    payment = PaymentInput.model_validate(
        {key: value for key, value in bank.items() if key != "currency"}
    )
    if (
        extracted.reported_payment_cents is not None
        and extracted.reported_payment_cents != payment.amount_cents
    ):
        raise PaymentNeedsReview("The source payment total differs from the bank total.")

    remittance = Remittance.model_validate(
        {
            "invoices": [
                {
                    "invoice_number": invoice.invoice_number,
                    "allocated_cents": invoice.allocated_cents,
                }
                for invoice in extracted.invoices
            ],
            "claims": [claim.model_dump() for claim in extracted.claims],
        }
    )

    engine = get_engine()
    try:
        with Session(engine) as session, session.begin():
            result = ingest_payment(session, payment, extractor=lambda _note: remittance)
        return result.model_dump(mode="json")
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--pdf", type=Path)
    source.add_argument("--image", type=Path)
    source.add_argument("--api-json", type=Path)
    parser.add_argument("--ocr-language", default="eng")
    parser.add_argument("--force-ocr", action="store_true", help="OCR every PDF page.")
    parser.add_argument("--bank-json", type=Path, help="Apply a confirmed bank payment to SPI.")
    args = parser.parse_args()
    if args.force_ocr and args.pdf is None:
        parser.error("--force-ocr requires --pdf.")

    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        parser.exit(1, "Set GROQ_API_KEY in the project's .env file.\n")

    try:
        with httpx.Client(
            base_url=GROQ_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=60,
        ) as client:
            if args.pdf is not None:
                extracted = extract_pdf(
                    client,
                    args.pdf,
                    ocr_language=args.ocr_language,
                    force_ocr=args.force_ocr,
                )
            elif args.image is not None:
                extracted = extract_image(client, args.image, ocr_language=args.ocr_language)
            else:
                extracted = extract_api_json(
                    client, args.api_json.read_text(encoding="utf-8-sig")
                )

        result = {"extraction": extracted.model_dump(mode="json")}
        if args.bank_json is not None:
            bank = json.loads(args.bank_json.read_text(encoding="utf-8-sig"))
            if not isinstance(bank, dict):
                raise ValueError("The bank payment file must contain one JSON object.")
            result["intake"] = apply_to_payment(extracted, bank)

    except (OSError, RuntimeError, ValueError, httpx.HTTPError) as error:
        parser.exit(1, f"Payment intake stopped: {error}\n")

    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()