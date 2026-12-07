/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, xml } from "@odoo/owl";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";

/**
 * Client action that embeds the standalone Management Report page inside the
 * Odoo web client. The Odoo app shell (and therefore the Accounting menu and
 * its submenus) stays visible in the same browser tab; only the content area
 * shows the report. The standalone `/management-report` route is still served
 * by `mp_management_report.controllers.main`.
 */
export class ManagementReportAction extends Component {
    static template = xml`
        <t t-name="mp_management_report.ManagementReportAction">
            <div class="o_mp_management_report" style="height:100%;display:flex;flex-direction:column;min-height:0;overflow:hidden;">
                <iframe
                    t-att-src="src"
                    title="Management Report"
                    name="mp_management_report_frame"
                    style="flex:1 1 auto;width:100%;border:0;min-height:0;"
                    sandbox="allow-same-origin allow-scripts allow-forms allow-popups allow-downloads allow-modals allow-top-navigation-by-user-activation"
                />
            </div>
        </t>`;

    static props = { ...standardActionServiceProps };

    get src() {
        // Odoo keeps its own chrome; the report renders inside the iframe.
        return "/management-report";
    }
}

registry.category("actions").add("mp_management_report.management_report", ManagementReportAction);
