module logic_c1aeec_tbl (
    input clk,
    input rst_n,
    input x,
    output [2:0] y
);
  reg [2:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 3'd0;
    else
      case (st)
        3'd0: case (x) 1'd0: st <= 3'd1; 1'd1: st <= 3'd1; endcase
        3'd1: case (x) 1'd0: st <= 3'd2; 1'd1: st <= 3'd2; endcase
        3'd2: case (x) 1'd0: st <= 3'd3; 1'd1: st <= 3'd3; endcase
        3'd3: case (x) 1'd0: st <= 3'd4; 1'd1: st <= 3'd4; endcase
        3'd4: case (x) 1'd0: st <= 3'd5; 1'd1: st <= 3'd6; endcase
        3'd5: case (x) 1'd0: st <= 3'd7; 1'd1: st <= 3'd6; endcase
        3'd6: case (x) 1'd0: st <= 3'd0; 1'd1: st <= 3'd0; endcase
        3'd7: case (x) 1'd0: st <= 3'd6; 1'd1: st <= 3'd6; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 3'd4;
      3'd1: o = 3'd4;
      3'd2: o = 3'd4;
      3'd3: o = 3'd4;
      3'd4: o = 3'd1;
      3'd5: o = 3'd1;
      3'd6: o = 3'd2;
      3'd7: o = 3'd1;
      default: o = 3'd0;
    endcase
  end
  assign y = o;
endmodule

module logic_c1aeec (
    input clk,
    input rst_n,
    input walk,
    output [2:0] lights
);
  wire [0:0] x_w = {walk};
  wire [2:0] y_w;
  logic_c1aeec_tbl u_tbl (.clk(clk), .rst_n(rst_n), .x(x_w), .y(y_w));
  assign {lights} = y_w;
endmodule
