import fitz

doc = fitz.open()

page1 = doc.new_page()
text1 = """RENTAL AGREEMENT

This Rental Agreement (the "Agreement") is made and entered into on this 7th day of August, 2026, by and between:

LANDLORD:
John Doe
123 Main Street, Cityville

TENANT:
Jane Smith
456 Oak Avenue, Townsville

1. PROPERTY:
The Landlord agrees to rent to the Tenant the property located at 789 Pine Road, Apartment 4B.

2. TERM:
The term of this lease shall be for 12 months, commencing on September 1, 2026, and ending on August 31, 2027.

3. RENT:
The monthly rent shall be $1,500, payable on the 1st of each month.
"""
page1.insert_text(fitz.Point(50, 50), text1, fontsize=12)

page2 = doc.new_page()
text2 = """4. SECURITY DEPOSIT:
A security deposit of $1,500 shall be paid by the Tenant upon signing this Agreement.

5. MAINTENANCE:
The Tenant agrees to keep the premises in good condition and promptly report any required repairs to the Landlord.

6. TERMINATION:
Either party may terminate this Agreement with a 30-day written notice prior to the end of the term.

IN WITNESS WHEREOF, the parties have executed this Agreement.

Landlord Signature: ___________________
Date: ______________

Tenant Signature: ___________________
Date: ______________
"""
page2.insert_text(fitz.Point(50, 50), text2, fontsize=12)

doc.save('sample_rental_agreement.pdf')
doc.close()
print('PDF created successfully.')
