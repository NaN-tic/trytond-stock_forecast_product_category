from trytond.model import fields
from trytond.pool import Pool, PoolMeta
from trytond.pyson import Eval


class Forecast(metaclass=PoolMeta):
    __name__ = 'stock.forecast'

    name = fields.Char("Name")


class ForecastCompleteAsk(metaclass=PoolMeta):
    __name__ = 'stock.forecast.complete.ask'

    all_products = fields.Boolean("All Products")
    all_categories = fields.Boolean("All Categories")
    categories = fields.Many2Many(
        'product.category', None, None, "Product Categories",
        states={'invisible': Eval('all_categories') | Eval('all_products')})

    all_suppliers = fields.Boolean(
        "All Suppliers", states={'invisible': Eval('all_products', False)},
        help="Include all active products with at least one product supplier. "
        "Products without a supplier are excluded.")
    suppliers = fields.Many2Many(
        'party.party', None, None, "Suppliers",
        states={'invisible': Eval('all_suppliers') | Eval('all_products')},
        help="Only the first supplier of each product is considered.")

    @classmethod
    def __setup__(cls):
        super().__setup__()
        cls.products.states['invisible'] = Eval('all_products')
        cls.all_categories.states['invisible'] = Eval('all_products')


class ForecastComplete(metaclass=PoolMeta):
    __name__ = 'stock.forecast.complete'

    def transition_complete(self):
        pool = Pool()
        Product = pool.get('product.product')
        Category = pool.get('product.category')
        ask = self.ask
        if (ask.all_products or ask.all_categories or ask.categories
                or ask.all_suppliers or ask.suppliers):
            domain = [*type(ask).products.domain,
                ('active', '=', True), ('template.active', '=', True)]
            if not ask.all_products:
                product_ids = set(map(int, ask.products))
                if ask.all_suppliers or ask.suppliers:
                    parties = set(ask.suppliers)
                    candidates = [('company', '=', ask.company.id)]
                    if not ask.all_suppliers:
                        candidates.append(('party', 'in', list(map(int, parties))))
                    for product in Product.search([*domain,
                                ('template.product_suppliers', 'where', candidates)]):
                        first = next(product.product_suppliers_used(
                                company=ask.company.id), None)
                        if first and (ask.all_suppliers or first.party in parties):
                            product_ids.add(product.id)
                categories = []
                if ask.all_categories:
                    categories = Category.search([('childs', '=', None)])
                elif ask.categories:
                    categories = Category.search([
                            ('parent', 'child_of', list(map(int, ask.categories))),
                            ])
                domain.append(['OR',
                        ('id', 'in', list(product_ids)),
                        ('template.categories', 'in', list(map(int, categories))),
                        ])
            ask.products = list(map(int, Product.search(domain)))
        return super().transition_complete()
