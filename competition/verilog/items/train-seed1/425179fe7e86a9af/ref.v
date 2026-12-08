module engine_b4475d_tbl (
    input clk,
    input rst_n,
    input [3:0] x,
    output [3:0] y
);
  reg [2:0] st;
  reg [3:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 3'd0;
    else
      case (st)
        3'd0: case (x) 4'd0: st <= 3'd0; 4'd1: st <= 3'd0; 4'd2: st <= 3'd0; 4'd3: st <= 3'd0; 4'd4: st <= 3'd0; 4'd5: st <= 3'd0; 4'd6: st <= 3'd0; 4'd7: st <= 3'd0; 4'd8: st <= 3'd1; 4'd9: st <= 3'd1; 4'd10: st <= 3'd2; 4'd11: st <= 3'd2; 4'd12: st <= 3'd3; 4'd13: st <= 3'd3; 4'd14: st <= 3'd4; 4'd15: st <= 3'd4; endcase
        3'd1: case (x) 4'd0: st <= 3'd1; 4'd1: st <= 3'd0; 4'd2: st <= 3'd1; 4'd3: st <= 3'd0; 4'd4: st <= 3'd1; 4'd5: st <= 3'd0; 4'd6: st <= 3'd1; 4'd7: st <= 3'd0; 4'd8: st <= 3'd1; 4'd9: st <= 3'd0; 4'd10: st <= 3'd1; 4'd11: st <= 3'd0; 4'd12: st <= 3'd1; 4'd13: st <= 3'd0; 4'd14: st <= 3'd1; 4'd15: st <= 3'd0; endcase
        3'd2: case (x) 4'd0: st <= 3'd2; 4'd1: st <= 3'd7; 4'd2: st <= 3'd2; 4'd3: st <= 3'd7; 4'd4: st <= 3'd2; 4'd5: st <= 3'd7; 4'd6: st <= 3'd2; 4'd7: st <= 3'd7; 4'd8: st <= 3'd2; 4'd9: st <= 3'd7; 4'd10: st <= 3'd2; 4'd11: st <= 3'd7; 4'd12: st <= 3'd2; 4'd13: st <= 3'd7; 4'd14: st <= 3'd2; 4'd15: st <= 3'd7; endcase
        3'd3: case (x) 4'd0: st <= 3'd3; 4'd1: st <= 3'd6; 4'd2: st <= 3'd3; 4'd3: st <= 3'd6; 4'd4: st <= 3'd3; 4'd5: st <= 3'd6; 4'd6: st <= 3'd3; 4'd7: st <= 3'd6; 4'd8: st <= 3'd3; 4'd9: st <= 3'd6; 4'd10: st <= 3'd3; 4'd11: st <= 3'd6; 4'd12: st <= 3'd3; 4'd13: st <= 3'd6; 4'd14: st <= 3'd3; 4'd15: st <= 3'd6; endcase
        3'd4: case (x) 4'd0: st <= 3'd4; 4'd1: st <= 3'd5; 4'd2: st <= 3'd4; 4'd3: st <= 3'd5; 4'd4: st <= 3'd4; 4'd5: st <= 3'd5; 4'd6: st <= 3'd4; 4'd7: st <= 3'd5; 4'd8: st <= 3'd4; 4'd9: st <= 3'd5; 4'd10: st <= 3'd4; 4'd11: st <= 3'd5; 4'd12: st <= 3'd4; 4'd13: st <= 3'd5; 4'd14: st <= 3'd4; 4'd15: st <= 3'd5; endcase
        3'd5: case (x) 4'd0: st <= 3'd5; 4'd1: st <= 3'd5; 4'd2: st <= 3'd5; 4'd3: st <= 3'd5; 4'd4: st <= 3'd5; 4'd5: st <= 3'd5; 4'd6: st <= 3'd5; 4'd7: st <= 3'd5; 4'd8: st <= 3'd1; 4'd9: st <= 3'd1; 4'd10: st <= 3'd2; 4'd11: st <= 3'd2; 4'd12: st <= 3'd3; 4'd13: st <= 3'd3; 4'd14: st <= 3'd4; 4'd15: st <= 3'd4; endcase
        3'd6: case (x) 4'd0: st <= 3'd6; 4'd1: st <= 3'd6; 4'd2: st <= 3'd6; 4'd3: st <= 3'd6; 4'd4: st <= 3'd6; 4'd5: st <= 3'd6; 4'd6: st <= 3'd6; 4'd7: st <= 3'd6; 4'd8: st <= 3'd1; 4'd9: st <= 3'd1; 4'd10: st <= 3'd2; 4'd11: st <= 3'd2; 4'd12: st <= 3'd3; 4'd13: st <= 3'd3; 4'd14: st <= 3'd4; 4'd15: st <= 3'd4; endcase
        3'd7: case (x) 4'd0: st <= 3'd7; 4'd1: st <= 3'd7; 4'd2: st <= 3'd7; 4'd3: st <= 3'd7; 4'd4: st <= 3'd7; 4'd5: st <= 3'd7; 4'd6: st <= 3'd7; 4'd7: st <= 3'd7; 4'd8: st <= 3'd1; 4'd9: st <= 3'd1; 4'd10: st <= 3'd2; 4'd11: st <= 3'd2; 4'd12: st <= 3'd3; 4'd13: st <= 3'd3; 4'd14: st <= 3'd4; 4'd15: st <= 3'd4; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 4'd8;
      3'd1: o = 4'd4;
      3'd2: o = 4'd5;
      3'd3: o = 4'd6;
      3'd4: o = 4'd7;
      3'd5: o = 4'd11;
      3'd6: o = 4'd10;
      3'd7: o = 4'd9;
      default: o = 4'd0;
    endcase
  end
  assign y = o;
endmodule

module engine_b4475d (
    input clk,
    input rst_n,
    input s_valid,
    input [1:0] s_data,
    input m_ready,
    output s_ready,
    output m_valid,
    output [1:0] m_data
);
  wire [3:0] x_w = {s_valid, s_data, m_ready};
  wire [3:0] y_w;
  engine_b4475d_tbl u_tbl (.clk(clk), .rst_n(rst_n), .x(x_w), .y(y_w));
  assign {s_ready, m_valid, m_data} = y_w;
endmodule
