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
from odoo import api, models, fields, _
from odoo.exceptions import UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    ins_crm_id = fields.Many2one(
        'crm.lead',
        string="CRM"
    )

    required_inspection = fields.Boolean(
        string="Required Inspection & Drawing",
        related='ins_crm_id.required_inspection',
        tracking=True
    )

    state = fields.Selection(
        selection_add=[
            ('revision', 'Revision'),
            ('waiting_finance_approval', 'Waiting Finance Approval'),
            ('waiting_estimation_approval', 'Waiting Estimation Approval'),
            ('estimation_approval', 'Estimation Approved'),
        ]
    )

    discount_approval_required = fields.Boolean(
        string="Discount Approval",
        compute='_compute_discount_approval'
    )
    maximum_allowed_discount = fields.Float(
        string="Allowed Discount"
    )
    discount_approval_state = fields.Selection([
        ('draft', 'No Approval'),
        ('waiting', 'Waiting Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], default='draft', tracking=True)

    is_discount_approver = fields.Boolean(
        string="Discount Approver",
        compute='_compute_discount_approver'
    )
    revision_count = fields.Integer(string="Revision Count",
                                    default=0)

    revision_quote = fields.Boolean(string="Revision Quote",
                                    default=False)
    parent_quote_id = fields.Many2one('sale.order',
                                      string='Parent Quote')
    parent_id = fields.Many2one(
        'sale.order',
        'parent')

    verified_lines = fields.One2many(
        'sale.verified.line',
        'sale_id',
        string="Verified Lines"
    )

    @api.depends('name', 'discount_approval_state', 'user_id')
    def _compute_discount_approver(self):
        for rec in self:
            rec.is_discount_approver = False
            approval_config = self.env['sales.discount.approval'].search([
                ('user_ids', 'in', self.user_id.id),
                ('company_id', '=', self.company_id.id),
                ('active', '=', True)
            ], limit=1)
            if approval_config and approval_config.approver_id:
                if self.env.user.id == approval_config.approver_id.id:
                    rec.is_discount_approver = True


    @api.depends('name','discount_approval_state','user_id')
    def _compute_discount_approval(self):
        for rec in self:
            total_price = 0.0
            rec.discount_approval_required = False
            if rec.user_id.has_group(
                    'majastic_homes.group_discount_manager_user'):
                rec.discount_approval_required = False
            if rec.state in ['revision','sale','cancel']:
                rec.discount_approval_required = False
            else:
                approval_config = self.env['sales.discount.approval'].search([
                    ('user_ids', 'in', rec.user_id.id),
                    ('company_id', '=', rec.company_id.id),
                    ('active', '=', True)
                ], limit=1)
                if approval_config:
                    if any(line.discount > approval_config.self_from for line
                           in rec.order_line.filtered(
                            lambda l: not l.display_type)):
                        rec.discount_approval_required = True
                    else:
                        for line in rec.order_line:
                            if line.product_id != rec.company_id.sale_discount_product_id:
                                amount = line.price_unit * line.product_uom_qty
                                total_price = total_price + amount
                        if total_price != rec.amount_untaxed:
                            discount_amount = total_price - rec.amount_untaxed
                            if discount_amount > 0:
                                discount_per = (discount_amount * 100) / total_price
                                if discount_per > approval_config.self_from:
                                    rec.discount_approval_required = True
                                else:
                                    rec.discount_approval_required = False
                            else:
                                rec.discount_approval_required = False
                        else:
                            rec.discount_approval_required = False
                else:
                    rec.discount_approval_required = False

    def action_open_related_inspection_task(self):
        return {
            'name': 'Inspection Task',
            'view_type': 'list',
            'view_mode': 'list,form',
            'res_model': 'project.task',
            'domain': [('crm_lead_id', '=', self.ins_crm_id.id),
                       ('_is_inspection_task', '=', True)],
            'type': 'ir.actions.act_window',
            'context': {'default_crm_lead_id': self.ins_crm_id.id, 'delete': False,
                        }
        }

    def action_related_design_task(self):
        return {
            'name': 'Design Task',
            'view_type': 'list',
            'view_mode': 'list,form',
            'res_model': 'project.task',
            'domain': [('crm_lead_id', '=', self.ins_crm_id.id),
                       ('_is_design_task', '=', True)],
            'type': 'ir.actions.act_window',
            'context': {'default_crm_lead_id': self.ins_crm_id.id, 'delete': False,
                        }
        }

    def action_refuse_task_estimation(self):
        revision_count = self.revision_count + 1
        if revision_count < 10:
            revision_str = " -0" + str(revision_count)
        else:
            revision_str = " -" + str(revision_count)
        order_lines = []
        for line in self.order_line:
            vals = {
                'display_type': line.display_type,
                'sequence': line.sequence,
                'name': line.name,
            }
            if not line.display_type:
                vals.update({
                    'product_id': line.product_id.id,
                    'name': line.name,
                    'product_uom_qty': line.product_uom_qty,
                    'price_unit': line.price_unit,
                    'tax_ids': [(6, 0, line.tax_ids.ids)],
                    'product_uom_id': line.product_uom_id.id,
                })
            order_lines.append((0, 0, vals))
        if self.parent_quote_id:
            name = self.parent_quote_id.name + str(revision_str)
            revise_order = self.env['sale.order'].sudo().create({
                'name': name,
                'revision_count': revision_count,
                'revision_quote': True,
                'parent_quote_id': self.parent_quote_id.id,
                'parent_id': self.id,
                'ins_crm_id': self.ins_crm_id.id if self.ins_crm_id else False,
                'partner_id': self.partner_id.id,
                'opportunity_id': self.ins_crm_id.id,
                'campaign_id': self.campaign_id.id,
                'medium_id': self.medium_id.id,
                'origin': self.ins_crm_id.name,
                'source_id': self.source_id.id,
                'company_id': self.company_id.id or self.env.company.id,
                'tag_ids': [(6, 0, self.tag_ids.ids)],
                'order_line': order_lines,
            })
        else:
            name = self.name + str(revision_str)
            revise_order = self.env['sale.order'].sudo().create({
                'name': name,
                'revision_count': revision_count,
                'revision_quote': True,
                'parent_quote_id': self.id,
                'parent_id': self.id,
                'ins_crm_id': self.ins_crm_id.id if self.ins_crm_id else False,
                'partner_id': self.partner_id.id,
                'opportunity_id': self.ins_crm_id.id,
                'campaign_id': self.campaign_id.id,
                'medium_id': self.medium_id.id,
                'origin': self.ins_crm_id.name,
                'source_id': self.source_id.id,
                'company_id': self.company_id.id or self.env.company.id,
                'tag_ids': [(6, 0, self.tag_ids.ids)],
                'order_line': order_lines,
            })
        self.state = 'revision'
        if revise_order:
            return {
                'name': 'Quotation',
                'view_mode': 'form',
                'res_model': 'sale.order',
                'res_id': revise_order.id,
                'type': 'ir.actions.act_window',
            }


    def action_request_approval(self):
        approval_config = self.env['sales.discount.approval'].search([
            ('user_ids', 'in', self.user_id.id),
            ('company_id', '=', self.company_id.id),
            ('active', '=', True)
        ], limit=1)
        if not approval_config:
            raise UserError(_("Please Configure Discount Approval Matrix !!"))
        if not approval_config.approver_id:
            raise UserError(_("Please Configure Approver In Approval Matrix !!"))
        approver_id = approval_config.approver_id
        self.discount_approval_state = 'waiting'
        if approver_id.partner_id.email:
            base_url = self.env['ir.config_parameter'].sudo().get_param(
                'web.base.url')
            record_url = f"{base_url}/web#id={self.id}&model={self._name}&view_type=form"
            body_html = f"""
                                        <p>Dear {approver_id.name},</p>
                                           <p>
                                           The Quotation {self.name} need discount approval please check the quotation.
                                           </p> 
                                           Sales Person : {self.user_id.name} Allowed Discount Limit : {approval_config.self_from}
                                              <p>
                                               Please Check the Quotation And take necessary action.
                                                </p>
                                              <p>
                                               Thank you for your support.
                                              </p>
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
                                                      View Quotation
                                                   </a>
                                               </p>
                                               <p>
                                                   Best regards,<br/>
                                                   {self.env.user.name}
                                               </p>
                                        """
            subject = _(
                'Need Discount Approval -  %s Quotation') % (
                          self.name)
            main_content = {
                'subject': subject,
                'author_id': self.env.user.partner_id.id,
                'body_html': body_html,
                'email_to': approver_id.partner_id.email,
            }
            self.env['mail.mail'].sudo().create(main_content).send()

    def action_approve_discount(self):
        self.discount_approval_state = 'approved'
        if self.user_id.partner_id.email:
            base_url = self.env['ir.config_parameter'].sudo().get_param(
                'web.base.url')
            record_url = f"{base_url}/web#id={self.id}&model={self._name}&view_type=form"
            body_html = f"""
                                        <p>Dear {self.user_id.name},</p>
                                           <p>
                                           The Quotation {self.name}  Discount  Requested is Approved
                                           </p> 
                                              <p>
                                               Please Check the Quotation And take necessary action.
                                                </p>
                                              <p>
                                               Thank you for your support.
                                              </p>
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
                                                      View Quotation
                                                   </a>
                                               </p>
                                               <p>
                                                   Best regards,<br/>
                                                   {self.env.user.name}
                                               </p>
                                        """
            subject = _(
                'Discount Request Approved -  %s Quotation') % (
                          self.name)
            main_content = {
                'subject': subject,
                'author_id': self.env.user.partner_id.id,
                'body_html': body_html,
                'email_to': self.user_id.partner_id.email,
            }
            self.env['mail.mail'].sudo().create(main_content).send()

    def action_reject_discount(self):
        self.discount_approval_state = 'rejected'
        if self.user_id.partner_id.email:
            base_url = self.env['ir.config_parameter'].sudo().get_param(
                'web.base.url')
            record_url = f"{base_url}/web#id={self.id}&model={self._name}&view_type=form"
            body_html = f"""
                                        <p>Dear {self.user_id.name},</p>
                                           <p>
                                           The Quotation {self.name}  Discount  Requested is Rejected
                                           </p> 
                                              <p>
                                               Please Check the Quotation And take necessary action.
                                                </p>
                                              <p>
                                               Thank you for your support.
                                              </p>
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
                                                      View Quotation
                                                   </a>
                                               </p>
                                               <p>
                                                   Best regards,<br/>
                                                   {self.env.user.name}
                                               </p>
                                        """
            subject = _(
                'Discount Request Rejected -  %s Quotation') % (
                          self.name)
            main_content = {
                'subject': subject,
                'author_id': self.env.user.partner_id.id,
                'body_html': body_html,
                'email_to': self.user_id.partner_id.email,
            }
            self.env['mail.mail'].sudo().create(main_content).send()

    def action_confirm(self):
        for order in self:
            if order.discount_approval_required == True:
                if order.discount_approval_state not in ['approved']:
                    raise UserError(_("Please Take Discount Approval"))
            order.ins_crm_id.quotation_type = 'approved'
            order.ins_crm_id.action_set_won_rainbowman()
        return super(SaleOrder, self).action_confirm()


    def action_related_quotation_all(self):
        if self.revision_quote:
            ids = [self.parent_quote_id.id]
            revision_ids = self.env['sale.order'].search([
                ('parent_quote_id', '=', self.parent_quote_id.id)
            ]).ids
            ids.extend(revision_ids)

            return {
                'name': 'Related Quotes',
                'view_type': 'list',
                'view_mode': 'list,form',
                'res_model': 'sale.order',
                'domain': [('id', 'in', ids),('id','!=',self.id)],
                'type': 'ir.actions.act_window',
                'context': {
                            'delete': False,
                            }
            }
        else:
            if self.state == 'revision':
                return {
                    'name': 'Related Quotes',
                    'view_type': 'list',
                    'view_mode': 'list,form',
                    'res_model': 'sale.order',
                    'domain': [('parent_quote_id', '=', self.id),
                               ('revision_quote', '=', True)],
                    'type': 'ir.actions.act_window',
                    'context': {
                                'delete': False,
                                }
                }

    def action_waiting_finance_approval(self):
        self.state = 'waiting_finance_approval'
        groups = [
            'majastic_homes.group_sale_finance_approver_user',
        ]
        users = self.env['res.users'].sudo().search([
            ('group_ids', 'in', [
                self.env.ref(group).id for group in groups
            ])
        ])
        for user in users:
            if user.partner_id.email:
                base_url = self.env['ir.config_parameter'].sudo().get_param(
                    'web.base.url')
                record_url = f"{base_url}/web#id={self.id}&model={self._name}&view_type=form"
                body_html = f"""
                                                  <p>Dear {user.name},</p>
                                                    <p>The Sales Order <b>{self.name}</b> requires Finance Approval.</p>
                                                          <p>Customer: {self.partner_id.name}</p>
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
                    'Finance Approval Required  -  %s') % (
                              self.name)
                main_content = {
                    'subject': subject,
                    'author_id': self.env.user.partner_id.id,
                    'body_html': body_html,
                    'email_to': user.partner_id.email,
                }
                self.env['mail.mail'].sudo().create(main_content).send()

    def action_approve_finance_verification(self):
        self.ensure_one()
        val_list = []
        check_list_ids = self.env['sale.approve.configuration'].search([('company_id','=',self.company_id.id)])
        if not check_list_ids:
            raise UserError(_(
                "Please Configure Verification Items In Sale Configuration!!"))
        for rec in check_list_ids:
            val_list.append((0, 0, {
                'name': rec.name,
                'is_verified': False,
            }))
        verify_wizard = self.env['sale.approve.wizard'].create({
            'sale_order_id': self.id,
            'verification_line_ids': val_list,
        })
        return {
            'name': 'Verification Item',
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'sale.approve.wizard',
            'res_id': verify_wizard.id,
            'target': 'new',
            'context': {
                'active_id': self.id,
            }
        }

    def action_approve_estimation_verification(self):
        self.state = 'estimation_approval'
        if self.user_id.partner_id.email:
            base_url = self.env['ir.config_parameter'].sudo().get_param(
                'web.base.url')
            record_url = f"{base_url}/web#id={self.id}&model={self._name}&view_type=form"
            body_html = f"""
                         <p>Dear {self.user_id.name},</p>
                           <p>The Sales Order <b>{self.name}</b>  Approved By Estimation Manager.</p>
                                 <p>Customer: {self.partner_id.name}</p>
                                   <p>Please review the Sales Order.</p>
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
                'Estimation Approved  -  %s') % (
                          self.name)
            main_content = {
                'subject': subject,
                'author_id': self.env.user.partner_id.id,
                'body_html': body_html,
                'email_to': self.user_id.partner_id.email,
            }
            self.env['mail.mail'].sudo().create(main_content).send()



class SaleVerifiedLine(models.Model):
    _name = 'sale.verified.line'
    _description = 'Sale Verified Line'
    _rec_name = 'name'

    name = fields.Char(
        string="Item Name"
    )

    user_id = fields.Many2one(
        'res.users',
         string="Verified User"
    )
    stage = fields.Selection(
        [('done', 'Done')]
    )

    sale_id = fields.Many2one(
        'sale.order',
        string="Sale"
    )

    remark = fields.Text(
        string="Remark"
    )

    verified_time = fields.Datetime(
        string='Verified on',
        default=fields.Datetime.now,
    )
