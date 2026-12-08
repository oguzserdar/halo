module unit_aebe6b_tbl (
    input clk,
    input rst,
    input [1:0] x,
    output [2:0] y
);
  reg [3:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (rst) st <= 4'd0;
    else
      case (st)
        4'd0: case (x) 2'd0: st <= 4'd0; 2'd1: st <= 4'd1; 2'd2: st <= 4'd2; 2'd3: st <= 4'd3; endcase
        4'd1: case (x) 2'd0: st <= 4'd1; 2'd1: st <= 4'd2; 2'd2: st <= 4'd3; 2'd3: st <= 4'd4; endcase
        4'd2: case (x) 2'd0: st <= 4'd2; 2'd1: st <= 4'd3; 2'd2: st <= 4'd4; 2'd3: st <= 4'd5; endcase
        4'd3: case (x) 2'd0: st <= 4'd3; 2'd1: st <= 4'd4; 2'd2: st <= 4'd5; 2'd3: st <= 4'd6; endcase
        4'd4: case (x) 2'd0: st <= 4'd4; 2'd1: st <= 4'd5; 2'd2: st <= 4'd6; 2'd3: st <= 4'd7; endcase
        4'd5: case (x) 2'd0: st <= 4'd5; 2'd1: st <= 4'd6; 2'd2: st <= 4'd7; 2'd3: st <= 4'd8; endcase
        4'd6: case (x) 2'd0: st <= 4'd0; 2'd1: st <= 4'd1; 2'd2: st <= 4'd2; 2'd3: st <= 4'd3; endcase
        4'd7: case (x) 2'd0: st <= 4'd0; 2'd1: st <= 4'd1; 2'd2: st <= 4'd2; 2'd3: st <= 4'd3; endcase
        4'd8: case (x) 2'd0: st <= 4'd0; 2'd1: st <= 4'd1; 2'd2: st <= 4'd2; 2'd3: st <= 4'd3; endcase
        default: st <= 4'd0;
      endcase
  end
  always @* begin
    case (st)
      4'd0: o = 3'd0;
      4'd1: o = 3'd0;
      4'd2: o = 3'd0;
      4'd3: o = 3'd0;
      4'd4: o = 3'd0;
      4'd5: o = 3'd0;
      4'd6: o = 3'd4;
      4'd7: o = 3'd5;
      4'd8: o = 3'd6;
      default: o = 3'd0;
    endcase
  end
  assign y = o;
endmodule

module unit_aebe6b (
    input clk,
    input rst,
    input [1:0] money,
    output sell,
    output [1:0] back
);
  wire [1:0] x_w = {money};
  wire [2:0] y_w;
  unit_aebe6b_tbl u_tbl (.clk(clk), .rst(rst), .x(x_w), .y(y_w));
  assign {sell, back} = y_w;
endmodule
