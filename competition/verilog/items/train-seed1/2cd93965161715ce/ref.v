module path_dadb21_tbl (
    input clk,
    input rst,
    input [1:0] x,
    output [2:0] y
);
  reg [2:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (rst) st <= 3'd0;
    else
      case (st)
        3'd0: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd1: case (x) 2'd0: st <= 3'd1; 2'd1: st <= 3'd2; 2'd2: st <= 3'd3; 2'd3: st <= 3'd4; endcase
        3'd2: case (x) 2'd0: st <= 3'd2; 2'd1: st <= 3'd3; 2'd2: st <= 3'd4; 2'd3: st <= 3'd5; endcase
        3'd3: case (x) 2'd0: st <= 3'd3; 2'd1: st <= 3'd4; 2'd2: st <= 3'd5; 2'd3: st <= 3'd6; endcase
        3'd4: case (x) 2'd0: st <= 3'd4; 2'd1: st <= 3'd5; 2'd2: st <= 3'd6; 2'd3: st <= 3'd7; endcase
        3'd5: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd6: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd7: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 3'd0;
      3'd1: o = 3'd0;
      3'd2: o = 3'd0;
      3'd3: o = 3'd0;
      3'd4: o = 3'd0;
      3'd5: o = 3'd4;
      3'd6: o = 3'd5;
      3'd7: o = 3'd6;
      default: o = 3'd0;
    endcase
  end
  assign y = o;
endmodule

module path_dadb21 (
    input clk,
    input rst,
    input [1:0] c,
    output v,
    output [1:0] q
);
  wire [1:0] x_w = {c};
  wire [2:0] y_w;
  path_dadb21_tbl u_tbl (.clk(clk), .rst(rst), .x(x_w), .y(y_w));
  assign {v, q} = y_w;
endmodule
