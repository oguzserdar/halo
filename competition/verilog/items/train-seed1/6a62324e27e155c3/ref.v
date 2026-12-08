module cell_555aea_tbl (
    input clk,
    input rst_n,
    input [2:0] x,
    output [2:0] y
);
  reg [2:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 3'd0;
    else
      case (st)
        3'd0: case (x) 3'd0: st <= 3'd0; 3'd1: st <= 3'd0; 3'd2: st <= 3'd0; 3'd3: st <= 3'd0; 3'd4: st <= 3'd1; 3'd5: st <= 3'd1; 3'd6: st <= 3'd2; 3'd7: st <= 3'd2; endcase
        3'd1: case (x) 3'd0: st <= 3'd1; 3'd1: st <= 3'd0; 3'd2: st <= 3'd1; 3'd3: st <= 3'd0; 3'd4: st <= 3'd6; 3'd5: st <= 3'd1; 3'd6: st <= 3'd7; 3'd7: st <= 3'd2; endcase
        3'd2: case (x) 3'd0: st <= 3'd2; 3'd1: st <= 3'd3; 3'd2: st <= 3'd2; 3'd3: st <= 3'd3; 3'd4: st <= 3'd4; 3'd5: st <= 3'd1; 3'd6: st <= 3'd5; 3'd7: st <= 3'd2; endcase
        3'd3: case (x) 3'd0: st <= 3'd3; 3'd1: st <= 3'd3; 3'd2: st <= 3'd3; 3'd3: st <= 3'd3; 3'd4: st <= 3'd1; 3'd5: st <= 3'd1; 3'd6: st <= 3'd2; 3'd7: st <= 3'd2; endcase
        3'd4: case (x) 3'd0: st <= 3'd4; 3'd1: st <= 3'd1; 3'd2: st <= 3'd4; 3'd3: st <= 3'd1; 3'd4: st <= 3'd4; 3'd5: st <= 3'd1; 3'd6: st <= 3'd4; 3'd7: st <= 3'd1; endcase
        3'd5: case (x) 3'd0: st <= 3'd5; 3'd1: st <= 3'd2; 3'd2: st <= 3'd5; 3'd3: st <= 3'd2; 3'd4: st <= 3'd5; 3'd5: st <= 3'd2; 3'd6: st <= 3'd5; 3'd7: st <= 3'd2; endcase
        3'd6: case (x) 3'd0: st <= 3'd6; 3'd1: st <= 3'd1; 3'd2: st <= 3'd6; 3'd3: st <= 3'd1; 3'd4: st <= 3'd6; 3'd5: st <= 3'd1; 3'd6: st <= 3'd6; 3'd7: st <= 3'd1; endcase
        3'd7: case (x) 3'd0: st <= 3'd7; 3'd1: st <= 3'd2; 3'd2: st <= 3'd7; 3'd3: st <= 3'd2; 3'd4: st <= 3'd7; 3'd5: st <= 3'd2; 3'd6: st <= 3'd7; 3'd7: st <= 3'd2; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 3'd4;
      3'd1: o = 3'd6;
      3'd2: o = 3'd7;
      3'd3: o = 3'd5;
      3'd4: o = 3'd3;
      3'd5: o = 3'd3;
      3'd6: o = 3'd2;
      3'd7: o = 3'd2;
      default: o = 3'd0;
    endcase
  end
  assign y = o;
endmodule

module cell_555aea (
    input clk,
    input rst_n,
    input s_valid,
    input s_data,
    input m_ready,
    output s_ready,
    output m_valid,
    output m_data
);
  wire [2:0] x_w = {s_valid, s_data, m_ready};
  wire [2:0] y_w;
  cell_555aea_tbl u_tbl (.clk(clk), .rst_n(rst_n), .x(x_w), .y(y_w));
  assign {s_ready, m_valid, m_data} = y_w;
endmodule
