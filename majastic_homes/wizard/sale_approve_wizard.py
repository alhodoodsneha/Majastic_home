# -*- coding: utf-8 -*-
#############################################################################

#    Alhodood Technologies.
#
#    Copyright (C) 2025-TODAY Alhodood Technologies(<https://www.alhodood.com>)
#    Author: Alhodood Technologies(<https://www.alhodood.com>)
#
#    You can modify it under the terms of the GNU Affero General Public License (AGPL v3), Version 3.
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
from odoo import fields, models, _
from odoo.exceptions import UserError

class SaleApproveLine(models.TransientModel):
    _name = 'sale.approve.wizard.line'
    _description = 'Sales Approve Line'

    name = fields.Char(string="Item Name")
    is_verified = fields.Boolean(
        string="Verified",
        default=False
    )
    configuration_id = fields.Many2one(
        'sale.approve.wizard',
        string="Configuration"
    )
    stage = fields.Selection(
        [('done', 'Done')]
    )

    remark = fields.Text(
        string="Remark"
    )

    def action_verify(self):
        self.is_verified = True
        self.stage = 'done'
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'sale.approve.wizard',
            'view_mode': 'form',
            'res_id': self.configuration_id.id,
            'target': 'new',
        }


class SaleApproveWizard(models.TransientModel):
    _name = 'sale.approve.wizard'
    _description = 'Verify Items'

    sale_order_id = fields.Many2one(
        'sale.order',
         string="Sale Order"
    )
    verification_line_ids = fields.One2many(
        'sale.approve.wizard.line',
        'configuration_id',
         string="Verification Lines"
    )

    def action_done_process(self):
        all_done = all(line.is_verified for line in self.verification_line_ids)
        if not all_done:
            raise UserError(_("Please do all the Verification !!"))
        for line in self.verification_line_ids:
            verified_line = self.env['sale.verified.line'].create({
                'name':line.name,
                'remark':line.remark,
                'user_id':self.env.user.id,
                'stage':'done',
                'sale_id':self.sale_order_id.id,
            })
        self.sale_order_id.state = 'waiting_estimation_approval'
        groups = [
            'majastic_homes.group_sale_estimation_approver_user',
        ]
        users = self.env['res.users'].sudo().search([
            ('group_ids', 'in', [
                self.env.ref(group).id for group in groups
            ])
        ])
        for user in users:
            if user.partner_id.email:
                base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
                record_url = f"{base_url}/web#id={self.sale_order_id.id}&model={self.sale_order_id._name}&view_type=form"
                body_html = f"""
                                                          <p>Dear {user.name},</p>
                                                            <p>The Sales Order <b>{self.sale_order_id.name}</b> requires Estimation Approval.</p>
                                                                  <p>Customer: {self.sale_order_id.partner_id.name}</p>
                                                                    <p>Please review and approve the Sales Order.</p>
                                                                     <p>Thank you.</p>
                                                                         <p>
                                                                     <a href="{record_url}"
                                                                        style="
                                                                            background-color:#0a6ebd;
                                                                            color:#ffffff;
                                                                            padding:8px 14px;
                                                                            text-decoration:none;
                                                                            border-radius:4px;
                                                                            display:inline-block;
                                                                        ">
                                                                        View Sales Order
                                                                     </a>
                                                                 </p>
                                                                 <p>
                                                                     Best regards,<br/>
                                                                     {self.env.user.name}
                                                                 </p>
                                                          """
                subject = _(
                    'Estimation Approval Required  -  %s') % (
                              self.sale_order_id.name)
                main_content = {
                    'subject': subject,
                    'author_id': self.env.user.partner_id.id,
                    'body_html': body_html,
                    'email_to': user.partner_id.email,
                }
                self.env['mail.mail'].sudo().create(main_content).send()

