module engine_38e3e9_tbl (
    input clk,
    input rst_n,
    input [1:0] x,
    output [3:0] y
);
  reg [3:0] st;
  reg [3:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 4'd0;
    else
      case (st)
        4'd0: case (x) 2'd0: st <= 4'd0; 2'd1: st <= 4'd1; 2'd2: st <= 4'd2; 2'd3: st <= 4'd3; endcase
        4'd1: case (x) 2'd0: st <= 4'd1; 2'd1: st <= 4'd2; 2'd2: st <= 4'd9; 2'd3: st <= 4'd4; endcase
        4'd2: case (x) 2'd0: st <= 4'd2; 2'd1: st <= 4'd9; 2'd2: st <= 4'd10; 2'd3: st <= 4'd5; endcase
        4'd3: case (x) 2'd0: st <= 4'd3; 2'd1: st <= 4'd4; 2'd2: st <= 4'd5; 2'd3: st <= 4'd6; endcase
        4'd4: case (x) 2'd0: st <= 4'd4; 2'd1: st <= 4'd5; 2'd2: st <= 4'd7; 2'd3: st <= 4'd8; endcase
        4'd5: case (x) 2'd0: st <= 4'd0; 2'd1: st <= 4'd1; 2'd2: st <= 4'd2; 2'd3: st <= 4'd3; endcase
        4'd6: case (x) 2'd0: st <= 4'd0; 2'd1: st <= 4'd1; 2'd2: st <= 4'd2; 2'd3: st <= 4'd3; endcase
        4'd7: case (x) 2'd0: st <= 4'd0; 2'd1: st <= 4'd1; 2'd2: st <= 4'd2; 2'd3: st <= 4'd3; endcase
        4'd8: case (x) 2'd0: st <= 4'd0; 2'd1: st <= 4'd1; 2'd2: st <= 4'd2; 2'd3: st <= 4'd3; endcase
        4'd9: case (x) 2'd0: st <= 4'd9; 2'd1: st <= 4'd10; 2'd2: st <= 4'd3; 2'd3: st <= 4'd7; endcase
        4'd10: case (x) 2'd0: st <= 4'd10; 2'd1: st <= 4'd3; 2'd2: st <= 4'd4; 2'd3: st <= 4'd11; endcase
        4'd11: case (x) 2'd0: st <= 4'd0; 2'd1: st <= 4'd1; 2'd2: st <= 4'd2; 2'd3: st <= 4'd3; endcase
        default: st <= 4'd0;
      endcase
  end
  always @* begin
    case (st)
      4'd0: o = 4'd0;
      4'd1: o = 4'd0;
      4'd2: o = 4'd0;
      4'd3: o = 4'd0;
      4'd4: o = 4'd0;
      4'd5: o = 4'd8;
      4'd6: o = 4'd11;
      4'd7: o = 4'd9;
      4'd8: o = 4'd12;
      4'd9: o = 4'd0;
      4'd10: o = 4'd0;
      4'd11: o = 4'd10;
      default: o = 4'd0;
    endcase
  end
  assign y = o;
endmodule

module engine_38e3e9 (
    input clk,
    input rst_n,
    input [1:0] money,
    output sell,
    output [2:0] back
);
  wire [1:0] x_w = {money};
  wire [3:0] y_w;
  engine_38e3e9_tbl u_tbl (.clk(clk), .rst_n(rst_n), .x(x_w), .y(y_w));
  assign {sell, back} = y_w;
endmodule
