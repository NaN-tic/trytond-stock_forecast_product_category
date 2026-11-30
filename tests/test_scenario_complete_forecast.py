import datetime
import unittest
from decimal import Decimal

from proteus import Model, Wizard
from trytond.modules.company.tests.tools import create_company
from trytond.tests.test_tryton import drop_db
from trytond.tests.tools import activate_modules


class TestCompleteForecast(unittest.TestCase):

    def setUp(self):
        drop_db()
        super().setUp()

    def tearDown(self):
        drop_db()
        super().tearDown()

    def test(self):
        config = activate_modules('stock_forecast_product_category')
        create_company(config=config)
        Category = Model.get('product.category')
        Product = Model.get('product.product')
        Template = Model.get('product.template')
        Supplier = Model.get('purchase.product_supplier')
        Party = Model.get('party.party')
        first_party = Party(name='Supplier A')
        first_party.save()
        second_party = Party(name='Supplier B')
        second_party.save()
        Uom = Model.get('product.uom')
        Location = Model.get('stock.location')
        Forecast = Model.get('stock.forecast')
        unit, = Uom.find([('name', '=', 'Unit')])
        warehouse, = Location.find([('code', '=', 'WH')])
        customer, = Location.find([('code', '=', 'CUS')])
        parent = Category(name='Parent')
        parent.save()
        leaf = Category(name='Leaf', parent=parent)
        leaf.save()
        other = Category(name='Other')
        other.save()
        for name, category in [('Parent product', parent), ('Leaf product', leaf),
                ('Other product', other), ('Uncategorized', None), ('Inactive', leaf)]:
            template = Template(name=name, default_uom=unit, list_price=Decimal(1))
            if category:
                template.categories.append(Category(category.id))
            template.save()
            product, = template.products
            if name == 'Leaf product':
                leaf_product = product
                Supplier(template=template, product=product, party=first_party,
                    sequence=2).save()
                Supplier(template=template, product=product, party=second_party,
                    sequence=1).save()
            if name in {'Other product', 'Inactive'}:
                Supplier(template=template, party=first_party).save()
            if name == 'Inactive':
                product.active = False
                product.save()

        today = datetime.date.today()
        for mode, expected in [
                ('manual', ['Parent product', 'Leaf product', 'Other product']),
                ('parent', ['Parent product', 'Leaf product']),
                ('categories', ['Leaf product', 'Other product']),
                ('supplier', ['Other product']),
                ('all_suppliers', ['Leaf product', 'Other product']),
                ('combined', ['Parent product', 'Leaf product', 'Other product']),
                ('products', ['Parent product', 'Leaf product', 'Other product',
                        'Uncategorized'])]:
            forecast = Forecast(warehouse=warehouse, destination=customer,
                from_date=today, to_date=today + datetime.timedelta(days=7))
            forecast.save()
            wizard = Wizard('stock.forecast.complete', [forecast])
            if mode == 'manual':
                wizard.form.categories.extend([Category(parent.id), other])
                wizard.form.products.append(Product(leaf_product.id))
            elif mode == 'parent':
                wizard.form.categories.append(Category(parent.id))
            elif mode == 'categories':
                wizard.form.all_categories = True
            elif mode == 'supplier':
                wizard.form.suppliers.append(Party(first_party.id))
            elif mode == 'all_suppliers':
                wizard.form.all_suppliers = True
            elif mode == 'combined':
                wizard.form.categories.append(Category(parent.id))
                wizard.form.suppliers.extend([Party(first_party.id), Party(second_party.id)])
            else:
                wizard.form.all_products = True
            wizard.execute('complete')
            forecast.reload()
            self.assertCountEqual([l.product.name for l in forecast.lines], expected)
