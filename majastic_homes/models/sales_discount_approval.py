#############################################################################
#    Alhodood Technologies.
#    Copyright (C) 2024-TODAY Alhodood Technologies(<https://www.alhodood.com>)
#    Author: Alhodood Technologies(<https://www.alhodood.com>)
#    You can modify it under the terms of the GNU Affero General Public License
#    (AGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License (AGPL v3) for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    (AGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
#############################################################################
from odoo import models, fields, _, api


class SalesDiscountApproval(models.Model):
    _name = 'sales.discount.approval'
    _description = 'Sales Discount Approval Configuration'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'created_by'

    created_by = fields.Many2one(
        'res.users',
        string="Created By",
        default=lambda self: self.env.user
    )

    company_id = fields.Many2one(
        'res.company',
        string="Company",
        default=lambda self: self.env.company,
    )

    user_ids = fields.Many2many(
        'res.users',
        string="Users",
        domain=lambda self: [('id', 'in', self._get_group_user_ids()),('company_ids', 'in', self.env.company.id)],
        required=True
    )

    self_from = fields.Float(
        string="Maximum allowed Discount (%)"
    )

    approver_id = fields.Many2one(
        'res.users',
        string="Approver"
    )

    active = fields.Boolean(
        default=True
    )

    @api.model
    def _get_group_user_ids(self):
        user_ids = self.env['res.users']
        group_user = self.env.ref('sales_team.group_sale_salesman',
                                  raise_if_not_found=False)
        group_manager = self.env.ref('sales_team.group_sale_manager',
                                     raise_if_not_found=False)
        group_all_leads = self.env.ref('sales_team.group_sale_salesman_all_leads',
                                     raise_if_not_found=False)

        if group_user:
            user_ids |= group_user.user_ids
        if group_manager:
            user_ids |= group_manager.user_ids
        if group_all_leads:
            user_ids |= group_all_leads.user_ids
        return user_ids.ids